"""Interactive, provenance-aware views of the project's recorded network data.

A top-level View selector answers the questions a governance/investment reader
brings — who is in the ecosystem, what is being prototyped, what is measured
and linked to what, where is it documented — over the purpose-built exports in
analysis/ (VIEW_RULES in export_ecosystem_views.py), followed by the two
pre-existing scope options. Every figure is read from those saved files;
nothing here is generated, scored, or inferred about impact or causation.

Guardrails (also stated on the page):
  * node size = structural connectivity, never impact;
  * projection ties = co-membership in source records, never collaboration;
  * no composite scores of any kind on this page.
"""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from file_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"

INCIDENCE = "Observed record incidence"
PROJECTION = "Derived co-membership projection"
VIEW_DIVIDER = "──────── programme views ────────"

# Reader-question views first (governance/investment readers), then the
# pre-existing scope options. Each entry names its saved export prefix and the
# representation it opens on (the Evaluation view opens on the incidence
# graph: the faithful record-to-entity view to use when challenged).
VIEWS: list[dict[str, str]] = [
    {"label": "Who is in the ecosystem? (Governance)",
     "prefix": "01_governance", "default": PROJECTION},
    {"label": "What is being prototyped? (Prototyping)",
     "prefix": "04_prototyping", "default": PROJECTION},
    {"label": "What is measured, and linked to what? (Evaluation)",
     "prefix": "05_evaluation", "default": INCIDENCE},
    {"label": "Where is it documented? (Territory)",
     "prefix": "06_zones_networks", "default": PROJECTION},
    {"label": VIEW_DIVIDER, "prefix": "", "default": PROJECTION},
    {"label": "What is the programme hearing? (Listening)",
     "prefix": "02_listening", "default": PROJECTION},
    {"label": "Who co-designs? (Co-creation)",
     "prefix": "03_cocreation", "default": PROJECTION},
    {"label": "Zones & networks (existing)",
     "prefix": "06_zones_networks", "default": INCIDENCE},
    {"label": "Everything recorded (existing)",
     "prefix": "ecosystem_hypergraph", "default": INCIDENCE},
]
CORE_TYPES = {"external_entity", "w4p_entity", "network", "zone", "prototype"}


# ─────────────────────────────────────────────────────────────────────────────
# loaders (shared across views, cached on content fingerprints)
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def load_network(prefix: str, kind: str, _fn: str, _fe: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load a saved graph export; do not create or infer new source records here.

    _fn/_fe are content fingerprints (file_fingerprint.fingerprint) — they form
    the cache key, so a regenerated export invalidates this entry on rerun.
    """
    nodes = pd.read_csv(ANALYSIS / f"{prefix}_{kind}_nodes.csv")
    edges = pd.read_csv(ANALYSIS / f"{prefix}_{kind}_edges.csv")
    nodes = nodes.rename(columns={"label": "Label", "id": "Id"})
    edges = edges.rename(columns={"source": "Source", "target": "Target"})
    for col in ("Id", "Label", "node_type"):
        if col not in nodes:
            nodes[col] = ""
    for col in ("Source", "Target"):
        if col not in edges:
            edges[col] = ""
    nodes["Id"] = nodes["Id"].astype(str)
    nodes["Label"] = nodes["Label"].fillna("").astype(str)
    nodes["node_type"] = nodes["node_type"].fillna("unknown").astype(str)
    edges["Source"] = edges["Source"].astype(str)
    edges["Target"] = edges["Target"].astype(str)
    if kind == "bipartite" and "hyperedge_type" not in nodes:
        # The full-ecosystem incidence export carries no hyperedge_type column;
        # the record type is the middle field of "hyperedge:<endpoint>:<id>".
        parsed = nodes["Id"].str.split(":", n=2, expand=True)
        nodes["hyperedge_type"] = parsed[1].where(nodes["node_type"].eq("hyperedge"))
    return nodes, edges


@st.cache_data(show_spinner=False)
def load_zone_summary(_fz: str) -> pd.DataFrame:
    """analysis/zone_activity_summary.csv — documented record counts per zone."""
    return pd.read_csv(ANALYSIS / "zone_activity_summary.csv")


def evaluation_link_stats(
    nodes: pd.DataFrame, edges: pd.DataFrame, representation: str,
) -> tuple[int, int]:
    """(separate groups, KPI-period <-> prototype links) for the evaluation
    export — computed live from the loaded graph, never hardcoded."""
    type_of = nodes.set_index("Id")["node_type"].to_dict()
    graph = nx.Graph()
    graph.add_nodes_from(nodes["Id"].tolist())
    graph.add_edges_from(edges[["Source", "Target"]].values)
    groups = nx.number_connected_components(graph) if graph.number_of_nodes() else 0

    pairs = list(edges[["Source", "Target"]].values)
    if representation == INCIDENCE:
        # A KPI period and a prototype linked through the same source record.
        attached: dict[str, list[str]] = {}
        for left, right in pairs:
            attached.setdefault(str(left), []).append(str(right))
            attached.setdefault(str(right), []).append(str(left))
        links = 0
        for node_id, kind in type_of.items():
            if kind != "hyperedge":
                continue
            neighbours = attached.get(node_id, [])
            kpis = sum(1 for n in neighbours if type_of.get(n) == "kpi_period")
            protos = sum(1 for n in neighbours if type_of.get(n) == "prototype")
            links += kpis * protos
    else:
        links = sum(
            1 for left, right in pairs
            if {type_of.get(str(left)), type_of.get(str(right))} == {"kpi_period", "prototype"}
        )
    return int(groups), int(links)


@st.cache_data(show_spinner=False)
def graph_layout(
    node_ids: tuple[str, ...],
    pairs: tuple[tuple[str, str, float], ...],
) -> dict[str, tuple[float, float]]:
    """Stable force-directed layout cached by the currently visible graph."""
    graph = nx.Graph()
    graph.add_nodes_from(node_ids)
    for left, right, weight in pairs:
        if left != right:
            graph.add_edge(left, right, weight=max(0.2, min(float(weight), 4.0)))
    if not graph:
        return {}
    positions = nx.spring_layout(graph, seed=31, iterations=45, weight="weight")
    return {node: (float(xy[0]), float(xy[1])) for node, xy in positions.items()}


def zone_scope(
    b_nodes: pd.DataFrame, b_edges: pd.DataFrame, zone_id: str,
) -> tuple[set[str], set[str], set[str]]:
    """(record ids, entity ids, allowed ids) for the bipartite zone filter.

    Membership is derived from the record-incidence graph: zone node -> its
    source records -> those records' entities. Projection keeps the entities;
    incidence keeps zone + records + entities.
    """
    types = dict(zip(b_nodes["Id"], b_nodes["node_type"]))
    graph = nx.Graph()
    graph.add_nodes_from(b_nodes["Id"].tolist())
    graph.add_edges_from(b_edges[["Source", "Target"]].values)
    records = {n for n in graph.neighbors(zone_id) if types.get(n) == "hyperedge"}
    entities: set[str] = set()
    for record in records:
        entities |= {n for n in graph.neighbors(record) if types.get(n) != "hyperedge"}
    entities.add(zone_id)
    return records, entities, entities | records | {zone_id}


# ─────────────────────────────────────────────────────────────────────────────
# page
# ─────────────────────────────────────────────────────────────────────────────
st.title("Network visualization")
st.caption(
    "Explore the recorded ecosystem structure before opening model and evidence results. "
    "The map describes data relationships; it does not establish impact or causation."
)

with st.container(border=True):
    st.markdown("**How to read a tie**")
    st.markdown(
        "In **Observed record incidence**, a line connects a source-record node to an "
        "entity represented in that record. In **Derived co-membership projection**, "
        "a line connects two entities that appear together in one or more records. "
        "That projected tie is a data construction, not proof of collaboration, "
        "influence, service delivery, or a causal pathway — co-mention in records is "
        "not evidence that two actors interacted. A missing line means unknown, "
        "not proof that no relationship exists."
    )

controls = st.columns([1.35, 1])
with controls[0]:
    # The divider entry only groups the list; picking it restores the last real
    # view (written back before the widget instantiates, then rerun).
    pending = st.session_state.get("_network_view_pending") or ""
    if pending:
        st.session_state["network_view"] = pending
        st.session_state["_network_view_pending"] = ""
    view_label = st.selectbox(
        "View",
        [v["label"] for v in VIEWS],
        key="network_view",
        help=("Each view is a saved, purpose-built export of the recorded network "
              "(analysis/<view>_bipartite|projection_*.csv). The first four answer a "
              "governance/investment question; the last two are the previous scope options."),
    )
    if view_label == VIEW_DIVIDER:
        st.session_state["_network_view_pending"] = (
            st.session_state.get("_network_view_last") or VIEWS[0]["label"]
        )
        st.rerun()
    st.session_state["_network_view_last"] = view_label
    view = next(v for v in VIEWS if v["label"] == view_label)

# Switching views re-opens that view's default representation (set before the
# segmented control instantiates, which is the only legal moment for it).
if st.session_state.get("_network_view_current") != view["label"]:
    st.session_state["_network_view_current"] = view["label"]
    st.session_state["network_representation"] = view["default"]
with controls[1]:
    representation = st.segmented_control(
        "Relationship representation",
        [INCIDENCE, PROJECTION],
        key="network_representation",
        help=("Incidence preserves the record-to-entity structure. Projection compresses "
              "each shared record into inferred entity-to-entity ties."),
    )
if representation is None:
    representation = view["default"]

prefix, kind = view["prefix"], ("bipartite" if representation == INCIDENCE else "projection")

try:
    nodes_all, edges_all = load_network(
        prefix, kind,
        fingerprint(ANALYSIS / f"{prefix}_{kind}_nodes.csv"),
        fingerprint(ANALYSIS / f"{prefix}_{kind}_edges.csv"),
    )
    b_nodes, b_edges = load_network(
        prefix, "bipartite",
        fingerprint(ANALYSIS / f"{prefix}_bipartite_nodes.csv"),
        fingerprint(ANALYSIS / f"{prefix}_bipartite_edges.csv"),
    )
except (OSError, pd.errors.ParserError) as exc:
    st.error(f"The saved network files could not be loaded: {exc}")
    st.stop()

# ── A3: evaluation callout — live numbers from the loaded graph ─────────────
if prefix == "05_evaluation":
    n_groups, kpi_links = evaluation_link_stats(nodes_all, edges_all, representation)
    st.info(
        f"Evaluation records form {n_groups} separate groups (computed from the loaded graph). "
        f"Only {kpi_links} links connect a KPI period to a prototype. "
        "This describes how measurement is linked to ventures in the source records; "
        "it is not a statement about how well any venture or network performs."
    )

# ── A2: zone filter (all views) — membership from the incidence graph ───────
zone_rows = b_nodes[b_nodes["node_type"] == "zone"]
if zone_rows.empty:
    st.caption(
        "Zone filter: not available in this view — its records do not carry zone membership."
    )
else:
    zone_label = st.selectbox(
        "Zone filter",
        ["All zones (no filter)"] + sorted(zone_rows["Label"].tolist()),
        key=f"network_zone::{prefix}",
        help=("Keeps entities that appear in at least one source record that also "
              "mentions the selected zone. Derived from the record-incidence graph "
              "of this view, not from activity locations."),
    )
    if zone_label != "All zones (no filter)":
        st.caption(
            f"Entities that appear in at least one source record that also mentions "
            f"{zone_label}. Co-presence in records — not activity location, "
            "collaboration, or causation."
        )
        zone_id = zone_rows.loc[zone_rows["Label"] == zone_label, "Id"].iloc[0]
        records, entities, allowed = zone_scope(b_nodes, b_edges, zone_id)
        if len(records) < 5:
            st.info(
                f"{zone_label} appears in only {len(records)} source record(s) of this "
                f"view ({len(entities)} entities) — too thin to draw as a network, so "
                "nothing is shown here. Documentation is uneven across the programme "
                "(full dataset: Necoclí 243 records · Bogotá 10 · Cartagena 3 — "
                "analysis/zone_activity_summary.csv). A thin graph reflects where records "
                "mention this zone, not where activity or impact is absent. "
                "Choose “All zones (no filter)” for the full recorded network."
            )
            st.stop()
        keep = allowed if kind == "bipartite" else entities
        nodes_all = nodes_all[nodes_all["Id"].isin(keep)]
        edges_all = edges_all[
            edges_all["Source"].isin(keep) & edges_all["Target"].isin(keep)
        ].copy()

if representation == INCIDENCE:
    endpoint_types = sorted(t for t in nodes_all["node_type"].unique() if t != "hyperedge")
    defaults = ([t for t in endpoint_types if t in CORE_TYPES]
                if prefix == "ecosystem_hypergraph" else endpoint_types)
    selected_types = st.multiselect(
        "Entity types to include",
        endpoint_types,
        default=defaults,
        key=f"network_incidence_types::{prefix}",
        help="Record nodes for the selected entity types are included automatically.",
    )
    hyper_nodes = nodes_all[nodes_all["node_type"] == "hyperedge"].copy()
    record_types = sorted(hyper_nodes.get("hyperedge_type", pd.Series(dtype=str))
                          .dropna().astype(str).unique())
    selected_records = st.multiselect(
        "Source-record types",
        record_types,
        default=record_types,
        key=f"network_incidence_records::{prefix}",
    )

    endpoint_nodes = nodes_all[nodes_all["node_type"].isin(selected_types)].copy()
    endpoint_ids = set(endpoint_nodes["Id"])
    hyper_nodes = hyper_nodes[hyper_nodes["hyperedge_type"].astype(str).isin(selected_records)]
    hyper_ids = set(hyper_nodes["Id"])
    visible_edges = edges_all[
        (edges_all["Source"].isin(endpoint_ids | hyper_ids))
        & (edges_all["Target"].isin(endpoint_ids | hyper_ids))
    ].copy()
    visible_edges = visible_edges[
        visible_edges["Source"].isin(endpoint_ids) | visible_edges["Target"].isin(endpoint_ids)
    ]
    visible_nodes = nodes_all[nodes_all["Id"].isin(
        set(visible_edges["Source"]) | set(visible_edges["Target"])
    )].copy()
    link_basis = "observed record memberships"
else:
    endpoint_types = sorted(nodes_all["node_type"].unique())
    defaults = ([t for t in endpoint_types if t in CORE_TYPES]
                if prefix == "ecosystem_hypergraph" else endpoint_types)
    selected_types = st.multiselect(
        "Entity types to include",
        endpoint_types,
        default=defaults,
        key=f"network_projection_types::{prefix}",
    )
    visible_nodes = nodes_all[nodes_all["node_type"].isin(selected_types)].copy()
    visible_ids = set(visible_nodes["Id"])

    # Multiple records can produce the same projected pair. Preserve that support
    # count rather than drawing a separate, visually indistinguishable line per record.
    projected = edges_all[
        edges_all["Source"].isin(visible_ids) & edges_all["Target"].isin(visible_ids)
    ].copy()
    pair_rows = []
    for (left, right), group in projected.groupby(
        projected.apply(lambda row: tuple(sorted((row["Source"], row["Target"]))), axis=1)
    ):
        support = (group["hyperedge_id"].nunique()
                   if "hyperedge_id" in group else len(group))
        record_names = sorted(group["hyperedge_type"].dropna().astype(str).unique()) \
            if "hyperedge_type" in group else []
        pair_rows.append({"Source": left, "Target": right,
                          "support": int(support), "record_types": ", ".join(record_names)})
    visible_edges = pd.DataFrame(pair_rows, columns=["Source", "Target", "support", "record_types"])
    max_support = int(visible_edges["support"].max()) if not visible_edges.empty else 1
    if max_support > 1:
        min_support = st.slider(
            "Minimum number of source records shared by a pair",
            min_value=1,
            max_value=max_support,
            value=1,
            key=f"network_support::{prefix}",
            help="This changes which derived ties are visible; it does not change their meaning.",
        )
        visible_edges = visible_edges[visible_edges["support"] >= min_support]
    link_basis = "derived entity pairs sharing source records"

if visible_edges.empty:
    st.info("No links match these filters. Try including more entity or source-record types.")
    st.stop()

incident_ids = set(visible_edges["Source"]) | set(visible_edges["Target"])
visible_nodes = visible_nodes[visible_nodes["Id"].isin(incident_ids)].copy()
degree_map: dict[str, int] = {}
for node_id in incident_ids:
    degree_map[node_id] = int(
        visible_edges["Source"].eq(node_id).sum() + visible_edges["Target"].eq(node_id).sum()
    )
visible_nodes["visible_degree"] = visible_nodes["Id"].map(degree_map).fillna(0).astype(int)

stats = st.columns(3)
stats[0].metric("Visible nodes", f"{len(visible_nodes):,}")
stats[1].metric("Visible links", f"{len(visible_edges):,}")
stats[2].metric("Link basis", "record incidence" if representation == INCIDENCE
                else "shared-record pairs")

if representation == INCIDENCE:
    observed = (visible_edges.get("is_observed", pd.Series(False, index=visible_edges.index))
                .astype(str).str.lower().eq("true")).sum()
    st.caption(
        f"Source: `analysis/{prefix}_bipartite_*.csv` · {observed:,} of {len(visible_edges):,} "
        "visible incidence rows are marked observed in the source files."
    )
else:
    st.caption(
        f"Source: `analysis/{prefix}_projection_*.csv`. Each visible line summarizes one or "
        "more shared-record projections and is marked/treated as derived, not directly observed."
    )

# Optional degree filter helps users move from an overview to a readable local map.
max_degree = int(visible_nodes["visible_degree"].max()) if not visible_nodes.empty else 0
degree_floor = st.slider(
    "Hide nodes with fewer visible links than",
    min_value=0,
    max_value=min(max_degree, 12),
    value=0,
    key=f"network_deg::{prefix}::{kind}",
    help="A filter for readability only; the resulting map is not the full graph.",
)
if degree_floor:
    keep_ids = set(visible_nodes.loc[visible_nodes["visible_degree"] >= degree_floor, "Id"])
    visible_edges = visible_edges[
        visible_edges["Source"].isin(keep_ids) & visible_edges["Target"].isin(keep_ids)
    ].copy()
    keep_ids = set(visible_edges["Source"]) | set(visible_edges["Target"])
    visible_nodes = visible_nodes[visible_nodes["Id"].isin(keep_ids)].copy()

if visible_nodes.empty or visible_edges.empty:
    st.info("No connected nodes remain at this degree threshold.")
    st.stop()

weight_col = "support" if "support" in visible_edges else None
pairs = tuple(
    (str(row.Source), str(row.Target), float(getattr(row, weight_col)) if weight_col else 1.0)
    for row in visible_edges.itertuples(index=False)
)
node_ids = tuple(visible_nodes["Id"].astype(str))
positions = graph_layout(node_ids, pairs)

fig = go.Figure()
edge_x: list[float | None] = []
edge_y: list[float | None] = []
for left, right, _ in pairs:
    if left not in positions or right not in positions:
        continue
    edge_x.extend([positions[left][0], positions[right][0], None])
    edge_y.extend([positions[left][1], positions[right][1], None])
fig.add_trace(go.Scatter(
    x=edge_x, y=edge_y, mode="lines",
    line=dict(width=0.7, color="rgba(91, 106, 123, 0.30)"),
    hoverinfo="skip", showlegend=False,
))

palette = ["#2563eb", "#0f766e", "#d97706", "#7c3aed", "#db2777", "#475569",
           "#0891b2", "#65a30d", "#c2410c", "#9333ea", "#334155"]
types = sorted(visible_nodes["node_type"].unique())
type_colors = {node_type: palette[i % len(palette)] for i, node_type in enumerate(types)}
for node_type in types:
    subset = visible_nodes[visible_nodes["node_type"] == node_type]
    subset = subset[subset["Id"].isin(positions)]
    if subset.empty:
        continue
    colors = ["#94a3b8" if node_type == "hyperedge" else type_colors[node_type]]
    fig.add_trace(go.Scatter(
        x=[positions[node_id][0] for node_id in subset["Id"]],
        y=[positions[node_id][1] for node_id in subset["Id"]],
        mode="markers",
        name=node_type.replace("_", " "),
        marker=dict(
            size=[8 + 2.1 * min(degree_map.get(node_id, 1), 12) ** 0.5
                  for node_id in subset["Id"]],
            color=colors[0], line=dict(width=1, color="white"), opacity=0.92,
        ),
        customdata=[
            [label[:120], node_type, degree_map.get(node_id, 0), node_id,
             str(row.get("is_observed", "")), str(row.get("is_inferred", ""))]
            for node_id, label, (_, row) in zip(subset["Id"], subset["Label"], subset.iterrows())
        ],
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>Type: %{customdata[1]}"
            "<br>Visible degree: %{customdata[2]}<br>ID: %{customdata[3]}"
            "<br>Observed flag: %{customdata[4]}"
            "<br>Inferred flag: %{customdata[5]}<extra></extra>"
        ),
    ))

fig.update_layout(
    height=690,
    template="plotly_white",
    margin=dict(l=10, r=10, t=20, b=10),
    legend_title_text="Node type",
    hoverlabel=dict(bgcolor="white"),
    xaxis=dict(visible=False),
    yaxis=dict(visible=False, scaleanchor="x", scaleratio=1),
    dragmode="pan",
)

# A4: the Territory view shows the zone-activity table beside the map (node
# size alone should never carry the counts).
is_territory = view["label"].startswith("Where is it documented")
map_slot = st.container()
side_col = None
if is_territory:
    left_col, side_col = st.columns([1.55, 1], gap="medium")
    map_slot = left_col

with map_slot:
    st.plotly_chart(fig, width="stretch", config={"scrollZoom": True, "displaylogo": False})
    st.caption(
        f"Interactive map: hover for node details; pan or zoom to inspect dense areas. "
        f"Visible links represent {link_basis}. Node size shows visible link count — "
        "structural connectivity, never impact or importance. Layout is a seeded "
        "force-directed display aid (seed 31), so distance and cluster position have "
        "no substantive interpretation; a missing link is unknown, not absence of a "
        "relationship."
    )

if side_col is not None:
    with side_col:
        st.markdown("**Documented activity by zone**")
        zsum = load_zone_summary(fingerprint(ANALYSIS / "zone_activity_summary.csv"))
        st.dataframe(
            zsum[["zone", "source_records", "prototypes"]],
            hide_index=True, width="stretch",
        )
        bar = px.bar(
            zsum.sort_values("source_records"), x="source_records", y="zone",
            orientation="h", text="source_records",
            labels={"source_records": "source records", "zone": ""},
            color_discrete_sequence=["#bb5a38"],
        )
        bar.update_layout(height=250, margin=dict(l=10, r=10, t=10, b=10),
                          showlegend=False, template="plotly_white")
        st.plotly_chart(bar, width="stretch", config={"displaylogo": False})
        st.caption(
            "Counts are documented source records (analysis/zone_activity_summary.csv) — "
            "documentation and programme activity, not an impact or performance ranking. "
            "The table sits beside the map because node size alone must not carry these "
            "numbers."
        )

node_options = ["— select a node —"] + [
    f"{r.Label or r.Id}  ·  {r.node_type}  ·  {r.Id}"
    for r in visible_nodes.sort_values(["node_type", "Label"])
        .itertuples(index=False)
]
selected_node = st.selectbox(
    "Inspect a node and its visible connections",
    node_options,
    key=f"network_inspector::{prefix}::{kind}",
)
if selected_node != node_options[0]:
    selected_id = selected_node.rsplit("  ·  ", 1)[-1]
    match = visible_nodes.loc[visible_nodes["Id"] == selected_id]
    if not match.empty:
        row = match.iloc[0]
        adjacent_ids = set(visible_edges.loc[
            (visible_edges["Source"] == selected_id) | (visible_edges["Target"] == selected_id),
            "Source",
        ]) | set(visible_edges.loc[
            (visible_edges["Source"] == selected_id) | (visible_edges["Target"] == selected_id),
            "Target",
        ])
        adjacent_ids.discard(selected_id)
        neighbors = visible_nodes[visible_nodes["Id"].isin(adjacent_ids)][["Label", "node_type", "Id"]]
        st.markdown(
            f"**{row['Label']}** · `{row['node_type']}` · "
            f"{degree_map.get(selected_id, 0)} visible links"
        )
        st.dataframe(neighbors, hide_index=True, width="stretch")

with st.expander("Data and interpretation notes"):
    st.markdown(
        "- **Incidence edges** preserve the hypergraph: one record can connect several entities. "
        "The lines are record membership relations, not measured interaction intensity.\n"
        "- **Projection edges** are generated by projecting those multi-entity records into "
        "entity pairs. They can imply a direct relationship that the underlying record did "
        "not state, so treat them as hypotheses for exploration — and describe records, "
        "not agents: two organisations drawn together here are co-mentioned in the same "
        "records, not shown to be interacting.\n"
        "- **Node size is structural connectivity, never impact or importance.** In several "
        "views the largest node is a zone, which reflects where documentation is "
        "concentrated, not what matters most.\n"
        "- **Zone concentration** (e.g. 243 records in Necoclí vs 10 in Bogotá and 3 in "
        "Cartagena) is documentation and programme activity — not a performance or impact "
        "ranking of places.\n"
        "- **Evaluation fragmentation** (separate groups of KPI records) is a "
        "measurement-linkage finding about the source records, not a performance result.\n"
        "- **An SDG link is an alignment label** on a record, not measured SDG performance.\n"
        "- This page computes **no composite scores**: no ecosystem-health index, no "
        "probabilities, no causal or ROI claims. The layout is computed for readability "
        "and is not a geographic map, community-detection result, or causal model. It uses "
        "a seeded spring model (seed 31) for reproducibility — not ForceAtlas2/LinLog, so "
        "it does not reproduce Gephi screenshots.\n"
        "- Use the **Claims & opinion dynamics** page for evidence records and model "
        "diagnostics; use the **Runs inventory** to inspect saved model and wind-tunnel runs."
    )
