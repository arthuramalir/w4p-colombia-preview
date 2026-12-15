"""Thematic map — where the documented themes sit on the territory.

Joins three provenance layers, all read-only:
  analysis/semantic_evidence.csv     verified claims (theme = controlled `issue`)
  analysis/hypergraph_incidence.csv  record -> zone (role=location) and
                                     record -> network (role=network) relations
  analysis/zone_activity_summary.csv documentation-volume asymmetry, shown in
                                     the caveat so the map cannot be misread

The API records carry zone RELATIONS, not coordinates, so this map is
zone-level by construction — three municipal-seat markers, never point-level.
"""
from __future__ import annotations

from pathlib import Path
from file_fingerprint import fingerprint

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from app_pages.basemaps import basemap

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"

# Approximate municipal-seat centroids (WGS84) of the three programme zones.
# The source data contain no coordinates; these anchor the zone markers only.
ZONE_COORDS = {
    "Necoclí": (8.6243, -76.5215),
    "Cartagena": (10.3910, -75.4794),
    "Bogotá": (4.7110, -74.0721),
}

# endpoint -> plain-language process stage (the honest "perspective" slice:
# whose process documented this claim).
STAGE_LABELS = {
    "session-listenings": "Listening sessions",
    "session-cocreations": "Co-creation sessions",
    "contrast-sessions": "Contrast sessions",
    "perceptions": "Participant perceptions",
    "protots": "Prototypes",
    "evaluation-kpis": "Evaluation KPIs",
    "kpi-briefings": "KPI briefings",
    "guides": "Guides",
    "communication-materials": "Communication materials",
    "newsletters": "Newsletters",
    "events": "Events",
    "workshops": "Workshops",
    "external-entitities": "External entities",
}

THEME_LABELS = {
    "gobernanza": "Governance", "turismo": "Tourism",
    "comercializacion": "Commercialisation", "formacion": "Training",
    "empleo": "Employment", "agro": "Agriculture", "ambiente": "Environment",
    "financiacion": "Finance", "genero": "Gender",
    "infraestructura": "Infrastructure", "juventud": "Youth",
    "territorio": "Territory", "etnicidad": "Ethnicity", "salud": "Health",
    "unmapped": "Unmapped (kept visible)",
}
# Stable earthy palette; one colour per theme so the map, bars and heatmap agree.
THEME_COLORS = {
    "gobernanza": "#de627b", "turismo": "#ae6a12", "comercializacion": "#527681",
    "formacion": "#248776", "empleo": "#315d7e", "agro": "#965c97",
    "ambiente": "#4081bc", "financiacion": "#a4553f", "genero": "#96668b",
    "infraestructura": "#5b6d8c", "juventud": "#b98b4a", "territorio": "#6e7f5c",
    "etnicidad": "#8c6d4f", "salud": "#7d8a7a", "unmapped": "#9a968a",
}
CREAM, TERRACOTTA = "#ffffff", "#de627b"


@st.cache_data(show_spinner=False)
def load_thematic(*fps: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per distinct claim, with zone and network attached via the
    record's own hypergraph relations (role-tagged in the source build)."""
    claims = pd.read_csv(ANALYSIS / "semantic_evidence.csv", dtype=str)
    index = pd.read_csv(ANALYSIS / "embeddings" / "claims_index.csv", dtype=str)
    inc = pd.read_csv(ANALYSIS / "hypergraph_incidence.csv", dtype=str)
    nodes = pd.read_csv(ANALYSIS / "hypergraph_nodes.csv", dtype=str)
    asym = pd.read_csv(ANALYSIS / "zone_activity_summary.csv")

    # the controlled 14-value `issue` label is built in build_embeddings.py and
    # lives in claims_index.csv, keyed by claim_id
    claims = claims.drop_duplicates("claim_id").merge(
        index[["claim_id", "issue"]], on="claim_id", how="left")

    label = dict(zip(nodes["node_id"], nodes["label"]))
    rel = inc[inc["node_type"].isin(["zone", "network"])]
    rec_key = ["source_endpoint", "source_record_id"]

    zone_of = (rel[rel["node_type"] == "zone"][rec_key + ["node_id"]]
               .drop_duplicates(rec_key).set_index(rec_key)["node_id"].map(label))
    net_of = (rel[rel["node_type"] == "network"][rec_key + ["node_id"]]
              .drop_duplicates(rec_key).set_index(rec_key)["node_id"].map(label))

    key = pd.MultiIndex.from_frame(claims[rec_key])
    claims["zone"] = zone_of.reindex(key).values
    claims["network"] = net_of.reindex(key).values
    claims["zone"] = claims["zone"].fillna("Unassigned")
    claims["network"] = claims["network"].fillna("Unrecorded partner")
    claims["issue"] = claims["issue"].fillna("unmapped").str.strip()
    claims["stage"] = claims["source_endpoint"].map(STAGE_LABELS).fillna("Other documents")
    return claims, asym


def themed_bar(counts: pd.Series, horizontal: bool = True) -> go.Figure:
    labels = [THEME_LABELS.get(i, i) for i in counts.index]
    colors = [THEME_COLORS.get(i, "#9a968a") for i in counts.index]
    if horizontal:
        fig = go.Figure(go.Bar(x=counts.values, y=labels, orientation="h",
                               marker_color=colors, text=counts.values,
                               textposition="outside"))
        fig.update_layout(height=max(240, 28 * len(counts) + 90), margin=dict(t=8, b=8))
    else:
        fig = go.Figure(go.Bar(x=labels, y=counts.values, marker_color=colors,
                               text=counts.values, textposition="outside"))
        fig.update_layout(height=280, margin=dict(t=8, b=8))
    fig.update_layout(paper_bgcolor=CREAM, plot_bgcolor=CREAM,
                      font_color="#18282d", showlegend=False)
    return fig


st.title("Document themes · source-record context")
semantic_view = st.radio('Explore statements', ['Nested perspectives', 'Territory and topic counts'], horizontal=True)
if semantic_view == 'Nested perspectives':
    from app_pages.nested_semantic_ui import render_nested
    render_nested()
    st.stop()
st.caption(
    "Themes in the general PDF corpus, including institutional reports, newsletters and listening-session reports. "
    "Territory follows source-record associations; it is not each statement's geographic scope."
)

claims, asym = load_thematic(*[fingerprint(ANALYSIS / p) for p in [
    "semantic_evidence.csv", "embeddings/claims_index.csv", "hypergraph_incidence.csv",
    "hypergraph_nodes.csv", "zone_activity_summary.csv"]])

asym_txt = ", ".join(
    f"**{int(r.source_records)}** records" for r in asym.itertuples()) + " (this corpus)"
with st.container(border=True):
    st.markdown("**How to read this map**")
    st.markdown(
        "- Marker size is the number of **verified claims in the current view**, "
        "colour is the **dominant theme** — not population, activity, or impact.\n"
        f"- Documentation is extremely unbalanced across zones — {asym_txt}. "
        "A dense zone means *more was written about it*, not more happened there.\n"
        "- Zones come from each record's own location relation; records without "
        "one appear as **Unassigned** in the counters, never silently dropped.\n"
        "- Marker positions are approximate municipal seats. This is descriptive "
        "evidence mapping — no causal or prevalence claim."
    )

# ── controls: theme focus + the two honest perspective slices ────────────────
order = claims["issue"].value_counts().index.tolist()
c1, c2, c3 = st.columns([2.0, 1.5, 1.5])
with c1:
    theme_sel = st.multiselect(
        "Themes", options=order, default=order,
        format_func=lambda i: f"{THEME_LABELS.get(i, i)} ({int((claims['issue'] == i).sum())})")
with c2:
    net_sel = st.selectbox("Partner (perspective)", ["All partners"]
                           + sorted(claims["network"].unique()))
with c3:
    stage_sel = st.selectbox("Process stage (perspective)", ["All stages"]
                             + sorted(claims["stage"].unique()))

view = claims[claims["issue"].isin(theme_sel)]
if net_sel != "All partners":
    view = view[view["network"] == net_sel]
if stage_sel != "All stages":
    view = view[view["stage"] == stage_sel]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Claims in view", f"{len(view):,}")
m2.metric("Zones covered", f"{view['zone'].nunique() - (1 if 'Unassigned' in set(view['zone']) else 0)}")
m3.metric("Partners", f"{(view['network'] != 'Unrecorded partner').sum() and view.loc[view['network'] != 'Unrecorded partner', 'network'].nunique()}")
m4.metric("Unassigned to a zone", f"{int((view['zone'] == 'Unassigned').sum())}")

# ── the map (OpenStreetMap tiles) ────────────────────────────────────────────
left, right = st.columns([1.45, 1])
with left:
    fig = go.Figure()
    zoned = view[view["zone"].isin(ZONE_COORDS)]
    for zone, g in sorted(zoned.groupby("zone")):
        lat, lon = ZONE_COORDS[zone]
        top = g["issue"].value_counts()
        dominant = top.index[0]
        breakdown = " · ".join(f"{THEME_LABELS.get(i, i)} {c}" for i, c in top.head(4).items())
        fig.add_trace(go.Scattermap(
            lat=[lat], lon=[lon], mode="markers+text",
            marker=dict(size=min(46, 14 + 2.4 * len(g) ** 0.6), opacity=0.85,
                        color=THEME_COLORS.get(dominant, "#9a968a")),
            name=f"{zone} · {THEME_LABELS.get(dominant, dominant)}",
            text=[f"{zone}  ({len(g)})"], textposition="bottom center",
            hovertemplate=f"<b>{zone}</b><br>{len(g)} claims in view<br>"
                          f"{breakdown}<extra></extra>",
        ))
    fig.update_layout(
        map=dict(style=basemap("themes"),
                 center={"lat": 7.4, "lon": -75.2}, zoom=5.3),
        showlegend=True, legend=dict(bgcolor="rgba(244,243,237,0.9)"),
        height=560, margin=dict(t=10, b=10, l=10, r=10),
        paper_bgcolor=CREAM, font_color="#18282d",
    )
    st.plotly_chart(fig, width="stretch")

with right:
    st.markdown("**Themes in view**")
    st.plotly_chart(themed_bar(view["issue"].value_counts()), width="stretch")

# ── the matrix behind the map ────────────────────────────────────────────────
st.markdown("**Zone × theme matrix** (the table behind the markers)")
matrix = pd.crosstab(view["zone"], view["issue"])
for issue in theme_sel:
    if issue not in matrix.columns:
        matrix[issue] = 0
matrix = matrix[[c for c in order if c in matrix.columns]]
heat = go.Figure(go.Heatmap(
    z=matrix.values,
    x=[THEME_LABELS.get(c, c) for c in matrix.columns],
    y=matrix.index.tolist(),
    colorscale=[[0.0, CREAM], [1.0, TERRACOTTA]],
    text=matrix.values, texttemplate="%{text}", textfont={"size": 11},
    hovertemplate="%{y} · %{x}: %{z} claims<extra></extra>",
    colorbar=dict(title="claims")))
heat.update_layout(height=110 + 34 * len(matrix), margin=dict(t=8, b=8),
                   paper_bgcolor=CREAM, font_color="#18282d", xaxis_tickangle=-30)
st.plotly_chart(heat, width="stretch")

# ── theme in focus: the verbatim evidence behind one colour ─────────────────
st.markdown("**Theme in focus — the sentences behind the colour**")
focus = st.selectbox("Theme", theme_sel,
                     format_func=lambda i: THEME_LABELS.get(i, i))
sample = view[view["issue"] == focus].head(6)
f1, f2 = st.columns([1, 1.4])
with f1:
    st.plotly_chart(themed_bar(view[view["issue"] == focus]["zone"].value_counts(),
                               horizontal=False), width="stretch")
    st.plotly_chart(themed_bar(view[view["issue"] == focus]["stage"].value_counts(),
                               horizontal=False), width="stretch")
with f2:
    if sample.empty:
        st.info("No claims for this theme under the current filters.")
    for _, r in sample.iterrows():
        with st.container(border=True):
            st.markdown(f"**{r['gloss_en']}**")
            st.markdown(f"> {r['source_sentence']}")
            st.caption(
                f"{r['source_pdf']} · p.{r['source_page']} · "
                f"{r['source_record_name']} · {r['stage']} · {r['network']} · {r['zone']}"
            )

st.caption(
    "Source: `analysis/semantic_evidence.csv` (every sentence verbatim-verified "
    "against its PDF page by `merge_claims.py`); zone and partner from each "
    "record's hypergraph relations. Counts describe documentation, not reality "
    "on the ground, and carry no causal claim."
)
