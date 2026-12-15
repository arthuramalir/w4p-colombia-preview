"""Overview and monitoring of uploaded territorial observations.

The view is deliberately descriptive: it does not estimate programme effects
or turn territorial indicators into investment recommendations.
"""
from __future__ import annotations

from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st


def _read_upload(upload, sheet_name: str | None) -> pd.DataFrame:
    raw = upload.getvalue()
    if upload.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(BytesIO(raw), sheet_name=sheet_name or 0)
    try:
        return pd.read_csv(BytesIO(raw), low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(BytesIO(raw), encoding="latin-1", low_memory=False)


def _pick(label: str, columns: list[str], guess: str | None, key: str, allow_none=False):
    options = (["— Not available —"] if allow_none else []) + columns
    index = options.index(guess) if guess in options else 0
    value = st.selectbox(label, options, index=index, key=key)
    return None if value == "— Not available —" else value


def _guess(columns: list[str], words: tuple[str, ...]) -> str | None:
    return next((col for col in columns if any(word in col.lower() for word in words)), None)


def render_territorial_monitoring() -> None:
    st.subheader("Territorial monitoring")
    st.caption(
        "A descriptive view of the quantitative context for Necoclí and its wider "
        "territory. Values retain their source and reference year; territorial "
        "trends do not measure Work4Progress outcomes or programme effects."
    )

    from app_pages.preview_cases import tourism_material, ROOT
    material = tourism_material((ROOT / "app_pages/necocli_tourism.py").read_text(encoding="utf-8-sig"))
    st.markdown("**Published indicators from the Necoclí tourism study**")
    st.dataframe(pd.DataFrame(material["BASELINE"],columns=["Indicator","Year","Necoclí","Urabá Norte","Urabá","Source"]),
                 hide_index=True, column_config={"Year":st.column_config.NumberColumn(format="%d")})
    st.caption("A dash indicates an unavailable comparison. Each row uses its own reference year.")
    with st.expander("Add a territorial dataset for trends and comparisons", expanded=False):
        upload = st.file_uploader(
            "Upload the structured observations table (CSV or Excel)",
            type=["csv", "xlsx", "xls"],
            key="territorial_monitoring_upload",
            help="Use the table containing the 12,850 observations, if available. Original files are read in memory and are not changed.",
        )
        if not upload:
            st.info(
                "The compiled 12,850-row table is not currently in the project data folders. "
                "Upload its structured CSV/Excel export here to populate the monitoring views. "
                "A table with one observation per row works best."
            )
            st.markdown(
                "**Useful columns:** indicator name, value, reference year, source, "
                "geographic level or territory, and unit. Crop name and measure "
                "(harvested area, production or yield) enable the agriculture view."
            )
            return

        sheet = None
        if upload.name.lower().endswith((".xlsx", ".xls")):
            try:
                workbook = pd.ExcelFile(BytesIO(upload.getvalue()))
                sheet = st.selectbox("Worksheet", workbook.sheet_names, key="territorial_monitoring_sheet")
            except Exception as exc:
                st.error(f"Could not read the workbook: {exc}")
                return
        try:
            frame = _read_upload(upload, sheet)
        except Exception as exc:
            st.error(f"Could not read this file: {exc}")
            return

        if frame.empty or len(frame.columns) < 2:
            st.warning("This file has no usable observation rows or columns.")
            return
        frame.columns = [str(c).strip() for c in frame.columns]
        cols = list(frame.columns)
        st.caption(f"Loaded {len(frame):,} rows × {len(cols):,} columns. Choose how the fields map to the monitoring view.")
        a, b, c = st.columns(3)
        with a:
            value_col = _pick("Numeric value", cols, _guess(cols, ("value", "valor", "dato", "measure", "amount", "total")), "tm_value")
            indicator_col = _pick("Indicator", cols, _guess(cols, ("indicator", "indicador", "variable", "metric", "nombre", "concepto")), "tm_indicator")
        with b:
            year_col = _pick("Reference year", cols, _guess(cols, ("year", "año", "vigencia", "periodo", "period")), "tm_year")
            source_col = _pick("Source", cols, _guess(cols, ("source", "fuente", "entidad", "publisher")), "tm_source", allow_none=True)
        with c:
            geography_col = _pick("Territory / geography", cols, _guess(cols, ("territory", "territorio", "municipio", "municipality", "departamento", "geography", "nivel")), "tm_geography", allow_none=True)
            unit_col = _pick("Unit", cols, _guess(cols, ("unit", "unidad", "measure_unit")), "tm_unit", allow_none=True)

        # Keep the selected file as the active session dataset, without writing it to disk.
        canonical = pd.DataFrame(index=frame.index)
        canonical["Indicator"] = frame[indicator_col].astype("string").str.strip()
        canonical["Value"] = pd.to_numeric(frame[value_col].astype(str).str.replace(",", "", regex=False), errors="coerce")
        canonical["Year"] = pd.to_numeric(frame[year_col].astype(str).str.extract(r"(\d{4})", expand=False), errors="coerce")
        canonical["Source"] = frame[source_col].astype("string").str.strip() if source_col else "Source not specified"
        canonical["Geography"] = frame[geography_col].astype("string").str.strip() if geography_col else "Geography not specified"
        canonical["Unit"] = frame[unit_col].astype("string").str.strip() if unit_col else "Unit not specified"
        canonical["Original row"] = frame.index + 1
        canonical = canonical.dropna(subset=["Indicator", "Value", "Year"])
        if canonical.empty:
            st.warning("No rows have a usable indicator, numeric value and four-digit reference year. Check the field selections and number format.")
            return
        st.session_state["territorial_monitoring_data"] = canonical
        st.session_state["territorial_monitoring_upload_name"] = upload.name
        st.session_state["territorial_monitoring_raw"] = frame
        st.session_state["territorial_monitoring_fields"] = {
            "crop": _guess(cols, ("crop", "cultivo", "producto_agricola", "rubro")),
            "year": year_col,
        }

    data = st.session_state.get("territorial_monitoring_data")
    if data is None or data.empty:
        return
    raw_frame = st.session_state.get("territorial_monitoring_raw", pd.DataFrame())
    field_map = st.session_state.get("territorial_monitoring_fields", {})

    # Restrict the overview to the selected territory where possible.
    geographies = sorted(data["Geography"].dropna().astype(str).unique().tolist())
    default_geo = next((g for g in geographies if "necocli" in g.lower() or "05490" in g), geographies[0])
    selected_geo = st.selectbox("Territory", geographies, index=geographies.index(default_geo), key="tm_geo_filter")
    local = data[data["Geography"].astype(str).eq(selected_geo)].copy()
    indicators = sorted(local["Indicator"].dropna().astype(str).unique().tolist())
    if not indicators:
        st.info("No indicators are available in this geography.")
        return

    st.caption(f"Source file: {st.session_state.get('territorial_monitoring_upload_name', 'uploaded dataset')} · {len(local):,} usable observations in selected geography")
    latest = local.sort_values("Year").groupby("Indicator", as_index=False).tail(1)
    latest = latest.sort_values("Indicator")
    years = local["Year"].dropna().astype(int)
    sources_n = local["Source"].nunique()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Indicators", f"{local['Indicator'].nunique():,}")
    k2.metric("Latest reference year", f"{years.max():.0f}" if not years.empty else "—")
    k3.metric("Sources represented", f"{sources_n:,}")
    k4.metric("Observations with usable values", f"{len(local):,}")

    overview, trends, crops, coverage = st.tabs(["Overview", "Trends & comparison", "Agriculture", "Coverage & records"])
    with overview:
        st.markdown("**Latest available observation by indicator**")
        st.dataframe(
            latest[["Indicator", "Value", "Unit", "Year", "Source"]].rename(columns={"Year": "Reference year"}),
            hide_index=True, width="stretch", column_config={"Value": st.column_config.NumberColumn(format="localized")},
        )
        st.caption("Latest year can differ by indicator. The table does not imply that all measures describe the same period or population.")

    with trends:
        chosen = st.selectbox("Indicator to inspect", indicators, key="tm_trend_indicator")
        series = local[local["Indicator"].astype(str).eq(chosen)].copy()
        series["Year"] = series["Year"].astype(int)
        # A year can have multiple source observations; retain source-level points and label them.
        fig = px.line(series.sort_values("Year"), x="Year", y="Value", color="Source", markers=True,
                      hover_data=["Unit", "Geography", "Original row"], title=chosen)
        fig.update_layout(legend_title_text="Source", xaxis_title="Reference year", yaxis_title=series["Unit"].iloc[0] if len(series) else "Value", margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig, width="stretch", key="tm_trend_chart")
        st.caption("Points are source observations. Multiple points in one year may reflect different sources or definitions; they are shown separately rather than averaged.")

        comparable_geos = sorted(data["Geography"].dropna().astype(str).unique().tolist())
        if len(comparable_geos) > 1:
            comparison = st.multiselect("Compare geographies for this indicator", comparable_geos, default=[selected_geo], key="tm_compare_geos")
            other = data[data["Indicator"].astype(str).eq(chosen) & data["Geography"].astype(str).isin(comparison)].copy()
            if not other.empty:
                other["Year"] = other["Year"].astype(int)
                comp_fig = px.line(other.sort_values("Year"), x="Year", y="Value", color="Geography", markers=True,
                                   hover_data=["Source", "Unit"], title=f"{chosen} by geography")
                comp_fig.update_layout(margin=dict(l=10, r=10, t=50, b=10), xaxis_title="Reference year", yaxis_title=other["Unit"].iloc[0])
                st.plotly_chart(comp_fig, width="stretch", key="tm_comparison_chart")
                st.caption("Check that geography, unit, denominator and definition match before interpreting differences.")

    with crops:
        crop_col = field_map.get("crop")
        if crop_col is None:
            st.info("No crop field was identified in this table. The agriculture view appears when a crop/product field and harvested area, production or yield observations are available.")
        else:
            # Use original uploaded fields to preserve agricultural dimensions and labels.
            crop_rows = raw_frame[raw_frame[crop_col].notna()].copy()
            metric_candidates = [c for c in raw_frame.columns if any(w in c.lower() for w in ("area", "área", "produccion", "producción", "rendimiento", "yield", "hectarea", "hectárea"))]
            if not metric_candidates:
                st.info("Crop names are present, but no area, production or yield field was detected.")
            else:
                metric_col = st.selectbox("Observed agricultural measure", metric_candidates, key="tm_crop_metric")
                agricultural_value = pd.to_numeric(crop_rows[metric_col].astype(str).str.replace(",", "", regex=False), errors="coerce")
                crop_rows["Observed value"] = agricultural_value
                crop_rows = crop_rows.dropna(subset=["Observed value"])
                if crop_rows.empty:
                    st.info("No numeric crop observations for this measure.")
                else:
                    crop_rows["Crop"] = crop_rows[crop_col].astype(str)
                    agr_year = field_map.get("year")
                    crop_rows["Reference year"] = pd.to_numeric(crop_rows[agr_year].astype(str).str.extract(r"(\d{4})", expand=False), errors="coerce")
                    crop_rows = crop_rows.dropna(subset=["Reference year"])
                    agr = crop_rows.groupby(["Reference year", "Crop"], as_index=False)["Observed value"].mean()
                    fig = px.line(agr, x="Reference year", y="Observed value", color="Crop", markers=True,
                                  title=f"Observed {metric_col} by crop")
                    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10))
                    st.plotly_chart(fig, width="stretch", key="tm_agriculture_chart")
                    st.caption("Observed crop history is descriptive. The illustrative agricultural scenario’s costs, adoption rates and additional productivity remain adjustable assumptions; observed yields do not identify investment effects or income/employment gains.")
                    st.dataframe(agr.sort_values(["Crop", "Reference year"]), hide_index=True, width="stretch")

    with coverage:
        st.markdown("**Coverage by indicator**")
        coverage_table = (local.groupby("Indicator", dropna=False)
                          .agg(Observations=("Value", "size"), First_year=("Year", "min"), Latest_year=("Year", "max"),
                               Sources=("Source", "nunique"), Units=("Unit", "nunique"))
                          .reset_index().sort_values("Indicator"))
        st.dataframe(coverage_table, hide_index=True, width="stretch")
        st.markdown("**Source counts**")
        st.dataframe(local.groupby("Source", dropna=False).size().rename("Observations").reset_index().sort_values("Observations", ascending=False), hide_index=True, width="stretch")
        st.markdown("**Rows used in this view**")
        st.dataframe(local.sort_values(["Indicator", "Year", "Source"]), hide_index=True, width="stretch")
        st.download_button("Download filtered observations", local.to_csv(index=False).encode("utf-8-sig"),
                           "territorial_observations_filtered.csv", "text/csv", key="tm_download")
