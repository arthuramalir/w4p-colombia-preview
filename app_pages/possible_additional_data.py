"""Possible additional data — Colombian open data that could strengthen the
decision-support prototype, and how it would (and would not) be used.

Read-only. Summarises three automated scrapes of Colombian public data:
  1. SECOP II contracts (cost benchmarks)            -> raw/colombia_search/secop2/
  2. DANE microdata catalogue (baseline/transition)   -> raw/colombia_search/dane/
  3. Socrata open data (territory, vulnerability,    -> raw/colombia_search/socrata/
     programme benchmarks)

Nothing here is merged into the model yet. Provenance: every row traces to a
public source and a script in the repo root.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SEARCH = ROOT / "raw" / "colombia_search"

st.title(":material/add_circle: Possible additional data — Colombian open data")
st.caption(
    "A reminder of what public Colombian data exists, how it could strengthen "
    "the prototype, and the honest limits of each source. Read-only; nothing "
    "here is merged into the model yet."
)

st.info(
    "None of these datasets can be linked person-by-person to the Work4Progress "
    "cohort (DANE removes identifiers; SISBEN is restricted). They are useful "
    "for **calibration, benchmarking and bounding** — not for measuring the "
    "programme's own effect. The only direct outcome source is the programme's "
    "own cohort (see the playbook docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md).",
    icon=":material/info:",
)

# ── 1. SECOP II ──────────────────────────────────────────────────────────────
st.subheader("1 · SECOP II — contract-level cost benchmarks")
st.markdown(
    "Script: `search_secop2_colombia.py`. Queries the Socrata API for dataset "
    "`jbjy-vk9h` (SECOP II Contratos Electrónicos) for every Urabá municipality "
    "× 26 search terms (260 queries)."
)
secop_dir = SEARCH / "secop2"
if secop_dir.exists():
    res = pd.read_csv(secop_dir / "secop2_search_results.csv", low_memory=False)
    prog = pd.read_csv(secop_dir / "secop2_programme_matches.csv", low_memory=False)
    st.metric("Unique contracts found", f"{len(res):,}")
    st.metric("High-signal programme matches", f"{len(prog):,}",
              help="Contracts whose object text matches an employment/entrepreneurship/training term.")
    with st.expander("High-signal term counts", expanded=False):
        cols = ["matched_high_signal_terms"]
        if "matched_high_signal_terms" in prog.columns:
            vc = prog["matched_high_signal_terms"].value_counts().head(15)
            st.dataframe(vc.rename("contracts").reset_index(), width="stretch", hide_index=True)
    with st.expander("How this would be used", expanded=False):
        st.markdown(
            "- Provide **order-of-magnitude ranges** for staff, delivery, travel "
            "and materials lines in the cost ledger (§6.2 of the playbook).\n"
            "- 'Cost per job' / 'cost per beneficiary' stress cases for the "
            "decision tool, always labelled as benchmarks from other programmes.\n"
            "- Filter by `ciudad` and `matched_high_signal_terms` to isolate "
            "training/entrepreneurship contracts in Urabá.\n"
            "- **Limit:** these are *other* programmes' contracts, not W4P's own "
            "spend. A contract value is not a unit cost: scope, duration, "
            "co-financing and price year must be matched before any line is used. "
            "The finance office's ledger remains the only source for actual cost."
        )
    st.caption("298 contracts match a high-signal term; 296 have a positive "
               "contract value (2 zero-value records are excluded from medians). "
               "114 contracts match more than one term, so term counts overlap.")
    st.caption(f"Files: `{secop_dir}` (secop2_search_results.csv, "
               f"secop2_programme_matches.csv, secop2_subject_matches.csv, "
               f"query_manifest.json, summary.md)")
else:
    st.warning("Not yet generated. Run `search_secop2_colombia.py`.")

# ── 2. DANE ──────────────────────────────────────────────────────────────────
st.subheader("2 · DANE microdata catalogue — baseline, transitions, care, trust")
st.markdown(
    "Script: `search_dane_catalog.py --discover`. Scrapes the DANE ANDA (NADA) "
    "catalogue for the datasets named in the playbook: ELCO 2019/2022, ELCA "
    "2010/2013/2016, ELPS 2012, GEIH 2023–2026, EMICRON 2023–2025, ENUT "
    "2012–2025, ECV, CNPV 2018, ECP 2007–2023."
)
dane_dir = SEARCH / "dane"
if dane_dir.exists():
    manifest = pd.read_csv(dane_dir / "dane_catalog_manifest.csv", low_memory=False)
    st.metric("Catalogs scraped", f"{manifest['catalog_id'].nunique()}")
    st.metric("Downloadable resources", f"{len(manifest):,}")
    with st.expander("Catalogs & resources", expanded=False):
        tbl = (manifest.groupby(["catalog_id", "title"])
               .size().reset_index(name="resources"))
        st.dataframe(tbl, width="stretch", hide_index=True)
    with st.expander("How this would be used", expanded=False):
        st.markdown(
            "- **ELCO/ELCA/GEIH**: national/regional paid-work transition rates, "
            "informality, earnings, hours, social security — to *calibrate and "
            "bound* plausible rates. GEIH is not representative at municipality "
            "level, so do not use Necoclí municipal estimates.\n"
            "- **EMICRON**: microenterprise sales, costs, employment, formality — "
            "for the business-strengthening package benchmarks.\n"
            "- **ENUT**: unpaid care and time use by sex — the empirical anchor for "
            "the care-burden link in the model.\n"
            "- **ECP**: trust in institutions, social capital, participation — "
            "the separate opinion track (not document discourse).\n"
            "- **ELPS/ELCA**: rural panel with employment history, social capital, "
            "migration, shocks — useful for Urabá-like contexts.\n"
            "- **Limit:** download requires free DANE ANDA registration + reCAPTCHA "
            "(links are in the manifest). ELCA files are on the Uniandes DataHub, "
            "not DANE. None of these are W4P's own cohort."
        )
    st.caption(f"Files: `{dane_dir}` (dane_catalog_manifest.csv, "
               f"dane_catalog_summary.md, dane_catalog_ids.json)")
else:
    st.warning("Not yet generated. Run `search_dane_catalog.py --discover`.")

# ── 3. Socrata ───────────────────────────────────────────────────────────────
st.subheader("3 · Socrata open data — territory, vulnerability, programme benchmarks")
st.markdown(
    "Script: `search_socrata_catalog.py`. Searches datos.gov.co and enriches each "
    "dataset with row counts, columns and a 3-row sample."
)
soc_dir = SEARCH / "socrata"
if soc_dir.exists():
    soc = pd.read_csv(soc_dir / "socrata_datasets.csv", low_memory=False)
    st.metric("Relevant datasets", f"{len(soc):,}")
    with st.expander("Datasets found", expanded=False):
        show = soc[["id", "name", "row_count", "n_columns", "attribution"]].copy()
        st.dataframe(show, width="stretch", hide_index=True)
    with st.expander("How this would be used", expanded=False):
        st.markdown(
            "- **DNP Sisbén Personas/Hogares/Vivienda** (4.5M / 1.6M / 1.4M rows): "
            "baseline vulnerability, household composition, spatial targeting for "
            "the Urabá municipalities (filter by `cod_mpio`).\n"
            "- **DNP Medición del Desempeño Municipal** (22k rows): territorial KPIs "
            "for Urabá — population, poverty, fiscal performance, services.\n"
            "- **SECOP II family** (contracts, processes, execution, adiciones, "
            "facturas, garantías, proveedores, rubros, ubicaciones): cost and "
            "execution benchmarks, supplier markets.\n"
            "- **SECOP Integrado** (22.9M rows): consolidated contracting view.\n"
            "- **DPS Más Familias en Acción** (3.96M) and **Jóvenes en Acción** "
            "(17M postulants): comparable programme benchmarks (cost, scale, "
            "beneficiary profiles) — not W4P's own data.\n"
            "- **Limit:** municipal SISBEN/Desempeño datasets are noise; prefer the "
            "DNP national extracts. Servicio Público de Empleo, RUAF, RUES, "
            "Confecámaras, Fondo Emprender and TerriData are not open datasets here "
            "— request via Tier-2 channels in the playbook."
        )
    st.caption(f"Files: `{soc_dir}` (socrata_datasets.csv, socrata_summary.md, "
               f"socrata_samples/*.csv)")
else:
    st.warning("Not yet generated. Run `search_socrata_catalog.py`.")

# ── 4. What is still missing ─────────────────────────────────────────────────
st.subheader("4 · What only the programme can produce (not in any public data)")
st.markdown(
    "| Missing piece | Schema in playbook | Why public data cannot supply it |\n"
    "|---|---|---|\n"
    "| Cohort file (baseline + 12-month follow-up) | §6.1 | No public dataset measures *this* programme's 12-month paid-work transition |\n"
    "| Cost ledger from actual disbursements | §6.2 | SECOP benchmarks are *other* programmes' costs |\n"
    "| Effect table (supported vs comparison) | §6.3 | Requires the programme's own cohort + a comparison design |\n"
    "| Opinion panel (trust, agency, participation) | §6.4 | ECP/LAPOP are national cross-sections, not programme panels |\n"
)

st.divider()
st.divider()
st.subheader("5 · Filtered to Urabá — ready-to-use subsets")
st.markdown(
    "Script: `filter_uraba_data.py`. Restricts SISBEN IV and Medición del Desempeño "
    "Municipal to the 10 Urabá municipalities, and re-slices the SECOP II "
    "programme matches to the same subset."
)
uraba_dir = SEARCH / "uraba"
if uraba_dir.exists():
    st.markdown(
        "- `sisben_personas_uraba.csv` — **60,534 sampled persons** (SISBEN IV), "
        "representing about **423,800 weighted people** across 10 municipalities. "
        "Sample poverty shares: A 41.6% / B 36.3% / C 18.0% / D 4.2%. Weighted "
        "shares: A 33.8% / B 37.5% / C 23.3% / D 5.4%.\n"
        "- `sisben_hogares_uraba.csv` — 18,969 sampled households.\n"
        "- `mdmp_uraba.csv` — 200 rows: 10 municipalities × 4 indicators × "
        "2016–2020. This is historical territorial context, not a current outcome.\n"
        "- `secop_programme_matches_uraba.csv` — 298 matched contracts; 296 have a "
        "positive value (Apartadó 274, Chigorodó 11, Carepa 7, Turbo 2, San Pedro "
        "de Urabá 2; one zero-value comodato in Turbo and one in Apartadó are "
        "excluded from medians).\n"
        "- `useful_data_scan.md` — full usefulness scan of every dataset."
    )
    st.caption("SISBEN is a sample of the SISBEN-eligible/registered population, "
               "not the general population. Sample counts and weighted population "
               "are different units; the weighted figure is the population estimate.")
    st.caption(f"Files: `{uraba_dir}`")
else:
    st.warning("Not yet generated. Run `filter_uraba_data.py`.")

st.divider()
st.subheader("6 · Benchmarks (calibration inputs, not programme costs)")
st.markdown(
    "Script: `build_benchmarks.py`. Computes calibration inputs from the "
    "downloaded Urabá data. Nothing here is a programme cost, a unit cost, or "
    "an effect estimate."
)
bench_dir = ROOT / "raw" / "colombia_search" / "benchmarks"
if bench_dir.exists():
    st.markdown(
        "- `secop_cost_benchmarks.csv` — 298 matched contracts; 296 with a positive "
        "value; overall median **37.8M COP**. Term medians overlap: emprendimiento "
        "**37.8M** (n=216), formación para el trabajo **40.4M** (n=79), empleabilidad "
        "**37.6M** (n=72), unidades productivas **41.5M** (n=26), economía popular "
        "**21.9M** (n=10).\n"
        "- `sisben_eligible_population.csv` — A+B priority population by "
        "municipality and zone. **47,110 sampled persons (77.8%)** represent "
        "**302,091 weighted people (71.3%)** of 423,825. The sampled share is not "
        "a population share.\n"
        "- `sisben_vulnerability_summary.csv` — sample and weighted poverty-group "
        "shares by municipality. Weighted A+B is 88.2% in Mutatá and 91.8% in "
        "Vigía del Fuerte (85.8% in Necoclí).\n"
        "- `dane_download_guide.md` — exact DANE download URLs + module lists "
        "for ELCO, GEIH, EMICRON, ENUT.\n"
        "- `benchmarks_summary.md` — human-readable summary with both units."
    )

    secop_path = bench_dir / "secop_cost_benchmarks.csv"
    if secop_path.exists():
        secop = pd.read_csv(secop_path)
        terms = (secop[secop["level"].eq("term")]
                 [["group", "n_contracts", "median_value_cop", "mean_value_cop"]]
                 .rename(columns={
                     "group": "Term", "n_contracts": "Contracts",
                     "median_value_cop": "Median COP",
                     "mean_value_cop": "Mean COP",
                 })
                 .sort_values("Contracts", ascending=False))
        st.markdown("**SECOP II contract values — other programmes, positive values only**")
        st.dataframe(
            terms, hide_index=True, width="stretch",
            column_config={
                "Contracts": st.column_config.NumberColumn(format="%d"),
                "Median COP": st.column_config.NumberColumn(format="%,.0f"),
                "Mean COP": st.column_config.NumberColumn(format="%,.0f"),
            },
        )
        st.caption(
            "Rows overlap: 114 of 298 contracts match more than one term, so "
            "counts are not additive. Two zero-value records are excluded. Turbo's "
            "two large contracts move the 'unidades productivas' mean, not its "
            "median. These are order-of-magnitude benchmarks, not unit costs."
        )

    elig_path = bench_dir / "sisben_eligible_population.csv"
    vuln_path = bench_dir / "sisben_vulnerability_summary.csv"
    if elig_path.exists() and vuln_path.exists():
        elig = pd.read_csv(elig_path)
        total = (elig[elig["zone"].eq("TOTAL")]
                 .set_index("municipio").sort_index())
        vuln = pd.read_csv(vuln_path).set_index("municipio").reindex(total.index)
        sis = pd.DataFrame({
            "Municipality": total.index,
            "Sampled persons": total["total_sample_rows"].to_numpy(),
            "A+B sampled %": total["priority_pct_sample"].to_numpy(),
            "Weighted people": total["total_weighted"].to_numpy(),
            "A+B weighted %": total["priority_pct_weighted"].to_numpy(),
            "A weighted %": vuln["pct_A_weighted"].to_numpy(),
            "B weighted %": vuln["pct_B_weighted"].to_numpy(),
            "C weighted %": vuln["pct_C_weighted"].to_numpy(),
            "D weighted %": vuln["pct_D_weighted"].to_numpy(),
            "Rural weighted %": vuln["rural_pct_weighted"].to_numpy(),
        })
        st.markdown("**SISBEN IV 2022 — A+B priority population**")
        st.dataframe(
            sis, hide_index=True, width="stretch",
            column_config={
                "Sampled persons": st.column_config.NumberColumn(format="%d"),
                "A+B sampled %": st.column_config.NumberColumn(format="%.1f%%"),
                "Weighted people": st.column_config.NumberColumn(format="%,.0f"),
                "A+B weighted %": st.column_config.NumberColumn(format="%.1f%%"),
                "A weighted %": st.column_config.NumberColumn(format="%.1f%%"),
                "B weighted %": st.column_config.NumberColumn(format="%.1f%%"),
                "C weighted %": st.column_config.NumberColumn(format="%.1f%%"),
                "D weighted %": st.column_config.NumberColumn(format="%.1f%%"),
                "Rural weighted %": st.column_config.NumberColumn(format="%.1f%%"),
            },
        )
        st.caption(
            "Rows are alphabetical — this is not a ranking. A+B means "
            "extreme/moderate poverty; C and D are excluded from that definition. "
            "Weighted shares use the expansion factor `fex`; sampled shares are "
            "not population shares. SISBEN covers the SISBEN-eligible/registered "
            "population, not the general population."
        )
    st.caption(f"Files: `{bench_dir}`")
else:
    st.warning("Not yet generated. Run `build_benchmarks.py`.")

st.caption(
    "Full search strategy and red flags: docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md. "
    "Scripts: search_secop2_colombia.py, search_dane_catalog.py, "
    "search_socrata_catalog.py, filter_uraba_data.py, build_benchmarks.py "
    "(repo root)."
)