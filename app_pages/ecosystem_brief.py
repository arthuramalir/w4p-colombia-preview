#!/usr/bin/env python
"""Mapping · recorded-network diagnostics - zones, readiness, structured views, full map (subtabs).

The first overview step for a governance reader, opened as subtabs in question
order: where is the activity (Zones), how ready is the structure and what
breaks if a hub leaves (Readiness & health), then purpose-built views
(governance, prototypes, evaluation, listening, co-creation), and finally the
complete ecosystem map. The prototype, evaluation and listening tabs use
boards, matrices and coverage tables instead of force layouts: the question
there is coverage and linkage, not proximity. The full map keeps the seeded,
fixed layout and is last because it is the hardest picture to read. Everything
is computed from saved projections plus the raw listening export; nothing here
infers impact or causation.

The full map uses NetworkX (analysis) + PyVis rendering with a SEEDED, FIXED
layout - positions are computed once and pinned, so the map never jiggles or
re-shuffles between renders (drag a node and it stays where you put it).
Readiness and stress-test numbers are live network metrics on the FULL
projection - they do not change with the map's display filters, and the
captions say so.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from itertools import chain
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from app_pages.basemaps import basemap
from pyvis.network import Network

from file_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"
PROJ = ANALYSIS  # projection files live directly in analysis/

# Same redaction contract as app.py: real names exist in the raw export and
# appear in the projection's node labels. Never render them. Loaded from a
# gitignored file (redact_names.json) so the names never appear in source.
def _load_redact() -> dict:
    cfg = ROOT / "redact_names.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}

REDACT = _load_redact()


def redact(text) -> str:
    if not isinstance(text, str):
        return text
    for bad, good in REDACT.items():
        text = re.sub(re.escape(bad), good, text, flags=re.IGNORECASE)
        text = re.sub(re.escape(bad.title()), good, text)
    return text


# pyvis's template links two jsdelivr CDN tags (bootstrap CSS + JS) that style
# the optional select/filter menus - both disabled here. vis-network itself is
# inlined by cdn_resources="in_line", so the graph needs nothing from the
# internet; the tags only add blocking fetches that can stall the iframe on
# networks that block the CDN. The pattern targets only real tags by URL, so
# it cannot touch the inlined library or the node/edge payload.
_CDN_TAG = re.compile(
    r'<(?:link|script)\b[^>]*https://cdn\.jsdelivr\.net[^>]*?(?:/>|>\s*</script>)'
)


def offline_graph_html(net) -> str:
    """Render a PyVis Network as one fully self-contained HTML string.

    cdn_resources="in_line" already embeds vis-network; this drops the two
    remaining CDN menu tags so the graph renders with no network access at
    all (government/NGO laptops behind filters included).
    """
    return _CDN_TAG.sub("", net.generate_html(notebook=True))


# Programme palette (config.toml chartCategoricalColors, extended). Colours are a
# display choice; the data attribute being coloured is always named in the UI.
TYPE_PALETTE = [
    "#de627b", "#527681", "#73bbae", "#bc2d82", "#4181bb", "#926e9c",
    "#315d7e", "#9a6b55", "#5f7f6a", "#847551", "#4f5d75", "#a0522d",
    "#6d7b5c", "#7d6b8a", "#3e7c7b", "#9c7a3c", "#6b4f3a",
]
BRIDGE_COLORS = {"top 10%": "#de627b", "middle": "#527681", "low": "#c3d0d5"}
GOOD, WARN, BAD = "#248776", "#ae6a12", "#a33f2b"


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode."""
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} - open from the app's navigation menu.")


# ─────────────────────────────────────────────────────────────────────────────
# data loading (cached on content fingerprints, like app.py)
# ─────────────────────────────────────────────────────────────────────────────
NODES_P = PROJ / "ecosystem_hypergraph_projection_nodes.csv"
EDGES_P = PROJ / "ecosystem_hypergraph_projection_edges.csv"
ZONES_P = ROOT / "processed" / "zones.csv"
ZSUM_P = ANALYSIS / "zone_activity_summary.csv"

# Purpose-built views behind the custom-graph subtabs: the same exports that
# back export_ecosystem_views.py and the Gephi workspaces (GRAPH_VISUALISATIONS).
VIEW_KEYS = ("01_governance", "04_prototyping", "05_evaluation",
             "02_listening", "03_cocreation")


def freeman_centralization(graph: nx.Graph) -> float:
    """Freeman degree centralization, 0 (flat) .. 1 (star)."""
    n = graph.number_of_nodes()
    if n <= 2:
        return 0.0
    degs = [d for _, d in graph.degree()]
    return float(sum(max(degs) - d for d in degs) / ((n - 1) * (n - 2)))


@st.cache_data(show_spinner=False)
def _graph_bundle(fn: str, fe: str) -> dict:
    """Full projection graph + health metrics + stress-test decay.

    Health numbers are ALWAYS computed on the full graph (not the map's
    display filter) so a governance reader sees one honest ecosystem state.
    """
    nodes = pd.read_csv(NODES_P)
    edges = pd.read_csv(EDGES_P)
    nodes["Id"] = nodes["Id"].astype(str)
    nodes["Label"] = nodes["Label"].fillna("").astype(str).map(redact)
    nodes["node_type"] = nodes["node_type"].fillna("unknown").astype(str)
    edges["Source"] = edges["Source"].astype(str)
    edges["Target"] = edges["Target"].astype(str)

    # Several records can project the same entity pair - keep the support count
    # instead of drawing duplicate lines (same rule as network_visualization).
    pair_key = edges.apply(lambda r: tuple(sorted((r["Source"], r["Target"]))), axis=1)
    support = edges.assign(_k=pair_key).groupby("_k")["hyperedge_id"].nunique()
    record_types = (edges.assign(_k=pair_key).groupby("_k")["hyperedge_type"]
                    .agg(lambda s: ", ".join(sorted(set(s.dropna().astype(str))))))
    dedup = (edges.assign(_k=pair_key).drop_duplicates("_k")[["Source", "Target", "_k"]]
             .set_index("_k"))
    dedup["support"] = support
    dedup["record_types"] = record_types

    graph = nx.Graph()
    graph.add_nodes_from(nodes["Id"])
    for row in dedup.itertuples():
        if row.Source != row.Target:
            graph.add_edge(row.Source, row.Target, support=int(row.support))

    n, m = graph.number_of_nodes(), graph.number_of_edges()
    comps = sorted((len(c) for c in nx.connected_components(graph)), reverse=True)
    giant_share = comps[0] / n if n and comps else 0.0
    orphan_share = (sum(1 for _, d in graph.degree() if d == 0) / n) if n else 0.0
    redundancy = (sum(1 for _, d in graph.degree() if d >= 2) / n) if n else 0.0

    articulations = set(nx.articulation_points(graph))
    fragility = len(articulations) / n if n else 0.0
    betweenness = nx.betweenness_centrality(graph)

    # One seeded layout for the whole projection: the map shows the same
    # picture on every render, and positions are pinned in the PyVis map
    # (physics off) so nothing drifts or re-shuffles between runs.
    pos = nx.spring_layout(graph, weight=None, seed=31, iterations=60)

    # ── Actor-level graph: organisations, networks and prototypes only ───────
    # Zones, themes and record types are documentary nodes. Including them in a
    # "who would we lose?" test makes the zone label look like the key actor.
    actor_types = {"external_entity", "w4p_entity", "network", "prototype"}
    actor_ids = set(nodes.loc[nodes["node_type"].isin(actor_types), "Id"])
    actor_graph = graph.subgraph(actor_ids).copy()
    a_n, a_m = actor_graph.number_of_nodes(), actor_graph.number_of_edges()
    a_comps = sorted((len(c) for c in nx.connected_components(actor_graph)), reverse=True)
    a_giant = a_comps[0] / a_n if a_n and a_comps else 0.0
    a_orphan = (sum(1 for _, d in actor_graph.degree() if d == 0) / a_n) if a_n else 0.0
    a_redundancy = (sum(1 for _, d in actor_graph.degree() if d >= 2) / a_n) if a_n else 0.0
    a_articulations = set(nx.articulation_points(actor_graph))
    a_fragility = len(a_articulations) / a_n if a_n else 0.0
    a_betweenness = nx.betweenness_centrality(actor_graph)

    # Actor bridges: high betweenness even when no single actor is an
    # articulation point. "Clusters if removed" is kept for articulation actors.
    bridge_rows = []
    for node_id in sorted(actor_graph.nodes(),
                          key=lambda v: a_betweenness.get(v, 0.0), reverse=True)[:12]:
        rest = actor_graph.copy()
        rest.remove_node(node_id)
        pieces = (len(list(nx.connected_components(rest)))
                  if rest.number_of_nodes() else 0)
        row = nodes.loc[nodes["Id"] == node_id]
        bridge_rows.append({
            "Entity": (row["Label"].iloc[0] if len(row) else node_id),
            "Type": (row["node_type"].iloc[0] if len(row) else "?"),
            "Links": int(actor_graph.degree(node_id)),
            "Betweenness": a_betweenness.get(node_id, 0.0),
            "Clusters if removed": pieces,
            "Single point of failure": "yes" if node_id in a_articulations else "no",
        })

    # ── Actor-level stress test: targeted (betweenness) vs random removal ────
    steps, trials = 6, 15
    fracs = [0.05 * (i + 1) for i in range(steps)]

    def _decay(g: nx.Graph, order: list, total: int) -> list[float]:
        out = []
        for f in fracs:
            k = int(round(f * total))
            h = g.copy()
            h.remove_nodes_from(order[:k])
            if h.number_of_nodes() == 0:
                out.append(0.0)
            else:
                out.append(max((len(c) for c in nx.connected_components(h)),
                               default=0) / total)
        return out

    target_order = sorted(actor_graph.nodes(),
                          key=lambda v: a_betweenness.get(v, 0.0), reverse=True)
    a_targeted = _decay(actor_graph, target_order, a_n)
    rng = np.random.default_rng(42)
    a_randomised = np.mean(
        [_decay(actor_graph, list(rng.permutation(list(actor_graph.nodes()))), a_n)
         for _ in range(trials)], axis=0)

    return dict(
        nodes=nodes, edges=edges, dedup=dedup, graph=graph, pos=pos,
        betweenness=betweenness,
        giant_share=giant_share, orphan_share=orphan_share,
        redundancy=redundancy, fragility=fragility,
        centralization=freeman_centralization(graph),
        density=nx.density(graph) if n > 1 else 0.0,
        components=len(comps), n=n, m=m,
        actor_graph=actor_graph, actor_n=a_n, actor_m=a_m,
        actor_components=len(a_comps), actor_giant_share=a_giant,
        actor_orphan_share=a_orphan, actor_redundancy=a_redundancy,
        actor_fragility=a_fragility,
        actor_centralization=freeman_centralization(actor_graph),
        actor_articulations=a_articulations,
        actor_bridges=pd.DataFrame(bridge_rows),
        actor_fracs=fracs, actor_targeted=a_targeted,
        actor_randomised=a_randomised,
    )


@st.cache_data(show_spinner=False)
def _zone_bundle(fz: str, fs: str) -> pd.DataFrame:
    zones = pd.read_csv(ZONES_P)
    loc = zones["location_json"].map(lambda s: json.loads(s) if pd.notna(s) else {})
    zones["lat"] = loc.map(lambda d: d.get("lat"))
    zones["lon"] = loc.map(lambda d: d.get("long"))
    # `name` collides with the itertuples Index attribute - rename it.
    zones = zones.rename(columns={"name": "zone_name"})
    zsum = pd.read_csv(ZSUM_P)
    return zones.merge(zsum, left_on="zone_name", right_on="zone", how="inner")


@st.cache_data(show_spinner=False)
def _view_bundle(view: str, fn: str, fe: str) -> dict:
    """One purpose-built graph: projection nodes/edges + a seeded layout.

    Labels pass through the page's redaction contract before they can reach a
    render (the listening export contains the two real names).
    """
    nodes = pd.read_csv(ANALYSIS / f"{view}_projection_nodes.csv")
    edges = pd.read_csv(ANALYSIS / f"{view}_projection_edges.csv")
    nodes["Id"] = nodes["Id"].astype(str)
    nodes["label"] = nodes["label"].fillna("").astype(str).map(redact)
    nodes["node_type"] = nodes["node_type"].fillna("unknown").astype(str)
    edges["Source"] = edges["Source"].astype(str)
    edges["Target"] = edges["Target"].astype(str)

    graph = nx.Graph()
    graph.add_nodes_from(nodes["Id"])
    for row in edges.itertuples():
        if row.Source != row.Target:
            graph.add_edge(row.Source, row.Target)
    return dict(
        nodes=nodes, edges=edges, graph=graph,
        pos=nx.spring_layout(graph, weight=None, seed=31, iterations=60),
        deg=dict(graph.degree()),
        components=nx.number_connected_components(graph),
    )


def _short(text, n: int = 38) -> str:
    text = str(text)
    return text if len(text) <= n else text[: n - 1] + "…"


def _names(obj) -> list[str]:
    """Names from an API relationship payload: {'data': [{'attributes': ...}]}."""
    if not isinstance(obj, dict):
        return []
    data = obj.get("data")
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        attrs = item.get("attributes") if isinstance(item, dict) else None
        if isinstance(attrs, dict) and attrs.get("name"):
            out.append(str(attrs["name"]))
    return out


def _one_name(obj, fallback: str) -> str:
    names = _names(obj)
    if names:
        return names[0]
    if isinstance(obj, dict) and isinstance(obj.get("data"), dict):
        attrs = obj["data"].get("attributes")
        if isinstance(attrs, dict) and attrs.get("name"):
            return str(attrs["name"])
    return fallback


def _number(value):
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _heatmap(
    matrix: pd.DataFrame,
    *,
    x_title: str,
    y_title: str,
    value_title: str,
    binary: bool = False,
    height: int | None = None,
) -> go.Figure:
    """Readable incidence/coverage matrix: filled cells carry the named count."""
    z = matrix.values
    if binary:
        text = [["●" if value else "" for value in row] for row in z]
        zmax = 1
    else:
        text = [["" if value == 0 else str(int(value)) for value in row] for row in z]
        zmax = max(1.0, float(np.nanmax(z)) if np.size(z) else 1.0)

    fig = go.Figure(go.Heatmap(
        z=z,
        x=[_short(c, 30) for c in matrix.columns],
        y=[_short(i, 44) for i in matrix.index],
        colorscale=[[0.0, "#ffffff"], [1.0, "#248776"]],
        zmin=0, zmax=zmax, showscale=False,
        text=text, texttemplate="%{text}",
        hovertemplate=(
            f"{y_title}: %{{y}}<br>{x_title}: %{{x}}"
            f"<br>{value_title}: %{{z}}<extra></extra>"
        ),
        xgap=2, ygap=2,
    ))
    fig.update_layout(
        template="plotly_white",
        height=height or max(320, 80 + 34 * len(matrix.index)),
        margin=dict(l=8, r=8, t=96, b=10),
        xaxis=dict(side="top", tickangle=-35, title=None, automargin=True),
        yaxis=dict(autorange="reversed", title=None, automargin=True),
    )
    return fig


@st.cache_data(show_spinner=False)
def _prototype_bundle(fn: str, fe: str) -> dict:
    """Prototype pipeline: one row per prototype, plus the theme incidence matrix."""
    nodes = pd.read_csv(ANALYSIS / "04_prototyping_projection_nodes.csv")
    edges = pd.read_csv(ANALYSIS / "04_prototyping_projection_edges.csv")
    nodes["Id"] = nodes["Id"].astype(str)
    nodes["label"] = nodes["label"].fillna("").astype(str).map(redact)
    nodes["node_type"] = nodes["node_type"].fillna("unknown").astype(str)
    edges["Source"] = edges["Source"].astype(str)
    edges["Target"] = edges["Target"].astype(str)
    label = nodes.set_index("Id")["label"].to_dict()
    ntype = nodes.set_index("Id")["node_type"].to_dict()

    rows = []
    for pid in nodes.loc[nodes["node_type"].eq("prototype"), "Id"]:
        touch = edges[(edges["Source"].eq(pid)) | (edges["Target"].eq(pid))]
        other = (set(touch["Source"]) | set(touch["Target"])) - {pid}
        networks = sorted(label[i] for i in other if ntype.get(i) == "network")
        themes = sorted(label[i] for i in other if ntype.get(i) == "topic")
        sdgs = sorted(label[i] for i in other if ntype.get(i) == "sdg")
        zones = sorted(label[i] for i in other if ntype.get(i) == "zone")
        rows.append({
            "id": pid,
            "prototype": label.get(pid, pid),
            "networks": networks,
            "themes": themes,
            "sdgs": sdgs,
            "zones": zones,
            "links": len(other),
            "network_group": (
                networks[0] if len(networks) == 1
                else "Multiple networks" if len(networks) > 1
                else "Unassigned"
            ),
        })
    table = pd.DataFrame(rows).sort_values(["network_group", "prototype"])
    all_themes = sorted({t for ts in table["themes"] for t in ts})
    matrix = pd.DataFrame(0, index=table["prototype"], columns=all_themes)
    for row in table.itertuples():
        for theme in row.themes:
            matrix.loc[row.prototype, theme] = 1
    return dict(nodes=nodes, edges=edges, table=table,
                themes=all_themes, matrix=matrix)


@st.cache_data(show_spinner=False)
def _evaluation_bundle(fn: str, fe: str, fp: str) -> dict:
    """Measurement coverage: KPI period -> prototype/network pairs, as a matrix."""
    nodes = pd.read_csv(ANALYSIS / "05_evaluation_projection_nodes.csv")
    edges = pd.read_csv(ANALYSIS / "05_evaluation_projection_edges.csv")
    nodes["Id"] = nodes["Id"].astype(str)
    nodes["label"] = nodes["label"].fillna("").astype(str).map(redact)
    nodes["node_type"] = nodes["node_type"].fillna("unknown").astype(str)
    edges["Source"] = edges["Source"].astype(str)
    edges["Target"] = edges["Target"].astype(str)
    label = nodes.set_index("Id")["label"].to_dict()
    ntype = nodes.set_index("Id")["node_type"].to_dict()

    proto_ids = sorted((i for i in nodes["Id"] if ntype.get(i) == "prototype"),
                       key=lambda i: label.get(i, i))
    net_ids = sorted((i for i in nodes["Id"] if ntype.get(i) == "network"),
                     key=lambda i: label.get(i, i))
    matrix = pd.DataFrame(0, index=[label[i] for i in proto_ids],
                          columns=[label[i] for i in net_ids])

    kpi_rows = []
    for _, group in edges.groupby("hyperedge_id", sort=False):
        ids = set(group["Source"]) | set(group["Target"])
        kpis = [i for i in ids if ntype.get(i) == "kpi_period"]
        protos = [i for i in ids if ntype.get(i) == "prototype"]
        nets = [i for i in ids if ntype.get(i) == "network"]
        for kpi in kpis:
            kpi_rows.append({
                "KPI period": label.get(kpi, kpi),
                "Prototypes": [label[p] for p in protos],
                "Networks": [label[n] for n in nets],
            })
        for proto in protos:
            for net in nets:
                matrix.loc[label[proto], label[net]] += 1

    kpi_df = pd.DataFrame(kpi_rows, columns=["KPI period", "Prototypes", "Networks"])
    all_kpi = {row["KPI period"] for row in kpi_rows}
    with_proto = {row["KPI period"] for row in kpi_rows if row["Prototypes"]}
    without_proto = all_kpi - with_proto
    no_proto_map = {}
    for row in kpi_rows:
        if row["KPI period"] not in with_proto:
            no_proto_map[row["KPI period"]] = ", ".join(row["Networks"]) or "No network"
    no_proto = pd.DataFrame(sorted(no_proto_map.items()),
                            columns=["KPI period", "Network"])

    net_rows = []
    for net in net_ids:
        net_label = label[net]
        rows = [row for row in kpi_rows if net_label in row["Networks"]]
        net_rows.append({
            "Network": net_label,
            "KPI periods": len({row["KPI period"] for row in rows}),
            "With a prototype": len({row["KPI period"] for row in rows if row["Prototypes"]}),
            "Prototypes named": len({p for row in rows for p in row["Prototypes"]}),
        })
    net_coverage = pd.DataFrame(
        net_rows, columns=["Network", "KPI periods", "With a prototype", "Prototypes named"])
    net_coverage = net_coverage.sort_values(
        ["KPI periods", "Network"], ascending=[False, True])

    # Order rows/columns by coverage so empty cells sit together and stay visible.
    matrix = matrix.loc[
        matrix.sum(axis=1).sort_values(ascending=False).index,
        matrix.sum(axis=0).sort_values(ascending=False).index,
    ]

    # Prototypes in the pipeline view that never appear in the evaluation view.
    pipeline_nodes = pd.read_csv(ANALYSIS / "04_prototyping_projection_nodes.csv")
    pipeline_protos = set(
        pipeline_nodes.loc[pipeline_nodes["node_type"].eq("prototype"), "label"].astype(str))
    proto_total = len(pipeline_protos)
    proto_no_kpi_all = len(pipeline_protos - set(matrix.index))

    graph = nx.Graph()
    graph.add_nodes_from(nodes["Id"])
    graph.add_edges_from(zip(edges["Source"], edges["Target"]))

    return dict(
        nodes=nodes, edges=edges, matrix=matrix, kpi_df=kpi_df,
        no_proto=no_proto, net_coverage=net_coverage,
        kpi_total=len(all_kpi), kpi_with_proto=len(with_proto),
        kpi_without_proto=len(without_proto),
        kpi_proto_links=sum(len(row["Prototypes"]) for row in kpi_rows),
        components=nx.number_connected_components(graph),
        proto_total=proto_total, proto_no_kpi_all=proto_no_kpi_all,
        proto_no_kpi=int((matrix.sum(axis=1) == 0).sum()),
        net_no_kpi=int((matrix.sum(axis=0) == 0).sum()),
    )


@st.cache_data(show_spinner=False)
def _listening_bundle(fs: str, fp: str, fz: str) -> dict:
    """Listening coverage from the raw sessions/perceptions, not the force layout."""
    sessions_raw = json.loads(
        (ROOT / "raw" / "session-listenings.json").read_text(encoding="utf-8"))["data"]
    perceptions_raw = json.loads(
        (ROOT / "raw" / "perceptions.json").read_text(encoding="utf-8"))["data"]
    zone_summary = pd.read_csv(ZSUM_P)

    sessions = []
    for rec in sessions_raw:
        attrs = rec.get("attributes", {})
        diversity = attrs.get("diversity_table") or {}
        if not isinstance(diversity, dict):
            diversity = {}
        sessions.append({
            "id": rec.get("id"),
            "zone": _one_name(attrs.get("zones"), "No zone"),
            "network": _one_name(attrs.get("network"), "No network"),
            "topics": _names(attrs.get("topics")),
            "attendance": _number(diversity.get("total")),
        })

    perceptions = []
    for rec in perceptions_raw:
        attrs = rec.get("attributes", {})
        perceptions.append({
            "id": rec.get("id"),
            "zone": _one_name(attrs.get("zones"), "No zone"),
            "network": _one_name(attrs.get("network"), "No network"),
            "topics": _names(attrs.get("topics")),
        })

    sdf = pd.DataFrame(sessions)
    pdf = pd.DataFrame(perceptions)

    zone_order = list(zone_summary["zone"].astype(str))
    for zone in sorted(set(sdf["zone"]) | set(pdf["zone"])):
        if zone not in zone_order:
            zone_order.append(zone)

    zone_rows = []
    for zone in zone_order:
        s = sdf[sdf["zone"].eq(zone)]
        p = pdf[pdf["zone"].eq(zone)]
        themes = set(chain.from_iterable(s["topics"])) | set(chain.from_iterable(p["topics"]))
        zone_rows.append({
            "Zone": zone,
            "Sessions": len(s),
            "With attendance total": int(s["attendance"].notna().sum()),
            "Recorded attendances": int(s["attendance"].fillna(0).sum()),
            "Perception records": len(p),
            "Themes": len(themes),
        })
    zone_df = pd.DataFrame(zone_rows)

    session_counts = Counter(t for ts in sdf["topics"] for t in ts)
    perception_counts = Counter(t for ts in pdf["topics"] for t in ts)
    theme_names = sorted(
        set(session_counts) | set(perception_counts),
        key=lambda t: (-session_counts[t], -perception_counts[t], t))
    theme_df = pd.DataFrame([
        {
            "Theme": theme,
            "Sessions": session_counts[theme],
            "% of sessions": session_counts[theme] / len(sdf) if len(sdf) else 0,
            "Perceptions": perception_counts[theme],
            "% of perceptions": perception_counts[theme] / len(pdf) if len(pdf) else 0,
        }
        for theme in theme_names
    ])

    top_themes = theme_df["Theme"].head(12).tolist()
    net_order = sdf["network"].value_counts().index.tolist()
    if "No network" in net_order:
        net_order.remove("No network")
        net_order.append("No network")
    net_matrix = pd.DataFrame(0, index=net_order, columns=top_themes)
    for row in sdf.itertuples():
        for theme in row.topics:
            if theme in top_themes:
                net_matrix.loc[row.network, theme] += 1

    n_no_zone = int(sdf["zone"].eq("No zone").sum())
    n_no_att = int(sdf["attendance"].isna().sum())
    attendance_total = int(sdf["attendance"].fillna(0).sum())
    perception_zones = sorted(pdf["zone"].unique())
    funnel = pd.DataFrame([
        ("Listening sessions", len(sdf), "sessions",
         "All listening records in the export."),
        ("With a zone", len(sdf) - n_no_zone, "sessions",
         f"{n_no_zone} session{'s' if n_no_zone != 1 else ''} "
         f"{'have' if n_no_zone != 1 else 'has'} no zone attached."),
        ("With an attendance total", len(sdf) - n_no_att, "sessions",
         f"{n_no_att} session{'s' if n_no_att != 1 else ''} "
         f"{'have' if n_no_att != 1 else 'has'} no recorded total."),
        ("Recorded attendances", attendance_total, "attendances",
         "Not unique people: the same person can attend more than one session."),
        ("Individual perception records", len(pdf), "records",
         ("Records appear in " + ", ".join(perception_zones) + "; not a response rate."
          if perception_zones else "No individual perception records in the export.")),
        ("Distinct themes coded", len(theme_names), "themes",
         "Union of session and perception themes."),
    ], columns=["Stage", "Count", "Unit", "What it is"])

    return dict(
        sessions=sdf, perceptions=pdf, zones=zone_df, themes=theme_df,
        top_themes=top_themes, net_matrix=net_matrix, funnel=funnel,
        all_themes=len(theme_names),
    )


def _cross_zone_brokers(nodes: pd.DataFrame, edges: pd.DataFrame) -> pd.DataFrame:
    """Actors named in records tagged with more than one zone (documentation view)."""
    zone_ids = set(nodes.loc[nodes["node_type"].eq("zone"), "Id"])
    label = nodes.set_index("Id")["Label"].to_dict()
    ntype = nodes.set_index("Id")["node_type"].to_dict()
    entity_zones: dict[str, set[str]] = {}
    degree = Counter()
    for row in edges.itertuples():
        if row.Source == row.Target:
            continue
        degree[row.Source] += 1
        degree[row.Target] += 1
        if row.Source in zone_ids and row.Target not in zone_ids:
            entity_zones.setdefault(row.Target, set()).add(str(label.get(row.Source, "")))
        elif row.Target in zone_ids and row.Source not in zone_ids:
            entity_zones.setdefault(row.Source, set()).add(str(label.get(row.Target, "")))

    wanted = {"external_entity", "w4p_entity", "network", "prototype"}
    rows = []
    for entity_id, zones in entity_zones.items():
        zones.discard("")
        if len(zones) < 2 or ntype.get(entity_id) not in wanted:
            continue
        rows.append({
            "Entity": str(label.get(entity_id) or entity_id),
            "Type": str(ntype.get(entity_id, "?")).replace("_", " "),
            "Zones": ", ".join(sorted(zones)),
            "Zone count": len(zones),
            "Documented links": int(degree.get(entity_id, 0)),
        })
    if not rows:
        return pd.DataFrame(columns=["Entity", "Type", "Zones", "Zone count", "Documented links"])
    out = pd.DataFrame(rows).sort_values(
        ["Zone count", "Documented links", "Entity"],
        ascending=[False, False, True])
    return out.drop_duplicates(["Entity", "Type", "Zones"]).reset_index(drop=True)


def _draw_view(b: dict, *, key: str, caption: str) -> None:
    """Deterministic force-directed map of one purpose-built view (Plotly).

    Seeded layout, fixed picture: the same export always renders the same way.
    Node size = number of documented ties; edges = co-appearance in records.
    """
    nodes, edges, pos, deg = b["nodes"], b["edges"], b["pos"], b["deg"]
    coord = {i: pos[i] for i in nodes["Id"] if i in pos}
    if not coord or edges.empty:
        st.info("This view has no linked pairs in the current export.")
        return

    ex, ey = [], []
    for r in edges.itertuples():
        if r.Source in coord and r.Target in coord and r.Source != r.Target:
            ex += [coord[r.Source][0], coord[r.Target][0], None]
            ey += [coord[r.Source][1], coord[r.Target][1], None]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ex, y=ey, mode="lines",
        line=dict(width=0.7, color="rgba(91, 86, 66, 0.35)"),
        hoverinfo="skip", showlegend=False,
    ))
    shown = nodes[nodes["Id"].isin(coord)]
    for i, (t, sub) in enumerate(shown.groupby("node_type")):
        hover = [
            f"<b>{row.label or row.Id}</b><br>{row.node_type}"
            f"<br>documented ties: {deg.get(row.Id, 0)}"
            for row in sub.itertuples()
        ]
        fig.add_trace(go.Scatter(
            x=[coord[v][0] for v in sub["Id"]],
            y=[coord[v][1] for v in sub["Id"]],
            mode="markers", name=str(t).replace("_", " "),
            marker=dict(
                size=[7 + 2.4 * float(np.sqrt(min(deg.get(v, 0), 80)))
                      for v in sub["Id"]],
                color=TYPE_PALETTE[i % len(TYPE_PALETTE)],
                line=dict(width=0.5, color="#ffffff"),
            ),
            hovertext=hover, hoverinfo="text",
        ))
    by_id = shown.set_index("Id")
    top = [i for i in sorted(coord, key=lambda v: deg.get(v, 0), reverse=True)[:12]
           if i in by_id.index]
    fig.add_trace(go.Scatter(
        x=[coord[i][0] for i in top], y=[coord[i][1] for i in top],
        mode="text", text=[str(v)[:26] for v in by_id.loc[top, "label"]],
        textposition="top center", hoverinfo="skip", showlegend=False,
    ))
    fig.update_layout(
        height=540,
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        plot_bgcolor="white",
        legend=dict(orientation="h", y=-0.02, x=0),
        margin=dict(l=10, r=10, t=10, b=10),
        uirevision=key,
    )
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    st.caption(caption)


def _readiness_row(label: str, value: float, invert: bool, help_text: str) -> None:
    display = 1.0 - value if invert else value
    colour = GOOD if display > 0.6 else WARN if display > 0.3 else BAD
    bar_w = max(2, min(100, round(display * 100)))
    lc, mc, rc = st.columns([0.16, 0.7, 0.14])
    with lc:
        st.markdown(f"<span style='font-size: 0.85rem; color: #6b6a5e;'>{label}</span>",
                    unsafe_allow_html=True)
    with mc:
        st.markdown(
            f'<div style="height: 16px; background: rgba(61,58,42,0.08); '
            f'border-radius: 8px; overflow: hidden;">'
            f'<span style="display: block; height: 100%; width: {bar_w}%; '
            f'background: {colour}; border-radius: 8px;"></span></div>',
            unsafe_allow_html=True)
    with rc:
        st.metric(label, f"{value:.2f}", help=help_text, label_visibility="collapsed")


public_view = globals().get("PUBLIC_VIEW")
if not public_view:
    st.title(":material/travel_explore: Mapping · Ecosystem overview")
    if st.button("Explore time & activity", icon=":material/timeline:", key="mapping_open_time"):
        st.session_state["mapping_tabs"] = "Time & activity"
        st.rerun()
    st.caption(
        "The recorded ecosystem at a glance - where activity concentrates, how robust "
        "the recorded structure is, and what the programme is building, measuring and "
        "hearing. Views use saved projections plus the raw listening export; a derived "
        "tie means *two entities appear in the same records*, not that they collaborate, "
        "influence each other, or produce impact."
    )

try:
    B = _graph_bundle(fingerprint(NODES_P), fingerprint(EDGES_P))
except (OSError, pd.errors.ParserError) as exc:
    st.error(f"The saved projection files could not be loaded: {exc}")
    st.stop()

nodes_all, graph = B["nodes"], B["graph"]

# ─────────────────────────────────────────────────────────────────────────────
# Subtabs (question order; the full map goes last - it is the hardest to read)
# ─────────────────────────────────────────────────────────────────────────────
if not public_view:
    (tab_z, tab_eh, tab_gv, tab_pt, tab_ev, tab_ls, tab_co, tab_fm, tab_time, tab_monitor) = st.tabs([
        "Zones",
        "Readiness & health",
        "Governance graph",
        "Prototypes",
        "Evaluation",
        "Listening",
        "Co-creation graph",
        "Full ecosystem map",
        "Time & activity",
        "Territorial monitoring",
    ], key="mapping_tabs", on_change="rerun")

if not public_view:
    with tab_monitor:
        from app_pages.territorial_monitoring import render_territorial_monitoring
        render_territorial_monitoring()

# ═════════════════════════════════ D · ZONES ═════════════════════════════════

def render_geography():
    st.subheader("Zones - where does project activity concentrate?")
    st.caption(
        "Recorded activity per programme zone, from the zone export joined with the "
        "activity summary. Marker size and colour = source records."
    )

    try:
        zb = _zone_bundle(fingerprint(ZONES_P), fingerprint(ZSUM_P))
    except (OSError, pd.errors.ParserError, json.JSONDecodeError) as exc:
        st.info(f"Zone data unavailable - {exc}")
        zb = pd.DataFrame()

    if zb.empty:
        st.info("No zones with coordinates found in the export.")
    else:
        total = int(zb["source_records"].sum())
        zb = zb.assign(share=zb["source_records"] / total if total else 0.0)
        top_zone = zb.loc[zb["share"].idxmax()]
        hhi = float((zb["share"] ** 2).sum())

        all_sessions = int(zb["listening_sessions"].sum())
        all_perceptions = int(zb["perceptions"].sum())
        top_sessions = int(top_zone["listening_sessions"])
        top_perceptions = int(top_zone["perceptions"])
        session_phrase = (
            f"all {all_sessions} zone-attributed listening sessions"
            if all_sessions and top_sessions == all_sessions
            else f"{top_sessions} of {all_sessions} zone-attributed listening sessions"
        )
        perception_phrase = (
            f"all {all_perceptions} individual perception records"
            if all_perceptions and top_perceptions == all_perceptions
            else f"{top_perceptions} of {all_perceptions} individual perception records"
        )
        st.markdown(
            f"> **{top_zone['zone_name']} accounts for "
            f"{int(top_zone['source_records'])} of {total} source records "
            f"({top_zone['share']:.0%}), {session_phrase}, and {perception_phrase}.** "
            "The other zones are documented through far fewer records; absence is a "
            "coverage gap, not evidence that nothing is happening there."
        )

        readiness_rows = []
        for r in zb.sort_values("source_records", ascending=False).itertuples():
            supports = []
            if r.listening_sessions:
                sessions_label = (
                    f"{int(r.listening_sessions)} listening "
                    f"session{'s' if r.listening_sessions != 1 else ''}")
                if r.perceptions:
                    record_label = (
                        f"{int(r.perceptions)} perception "
                        f"record{'s' if r.perceptions != 1 else ''}")
                    supports.append(f"{sessions_label} with {record_label}")
                else:
                    supports.append(f"{sessions_label} (no perception records)")
            if r.prototypes:
                supports.append(
                    f"{int(r.prototypes)} prototype "
                    f"link{'s' if r.prototypes != 1 else ''}")
            if r.cocreation_sessions:
                supports.append(
                    f"{int(r.cocreation_sessions)} co-creation "
                    f"session{'s' if r.cocreation_sessions != 1 else ''}")
            if r.events:
                supports.append(
                    f"{int(r.events)} event{'s' if r.events != 1 else ''}")
            if r.source_records >= 50:
                supports.append("full structural stress test")
            if not supports:
                supports.append("presence only")

            cannot = []
            if r.perceptions == 0:
                cannot.append("perception coverage")
            if r.listening_sessions == 0:
                cannot.append("listening claims")
            if r.source_records < 50:
                cannot.append("network-level readiness claims")
            if r.prototypes == 0:
                cannot.append("prototype pipeline claims")
            cannot.append("representative population claims")

            if r.source_records >= 50 and r.listening_sessions:
                status = "Full structural"
            elif r.source_records >= 10:
                status = "Coverage only"
            else:
                status = "Presence only"

            readiness_rows.append({
                "Zone": r.zone_name,
                "Records": int(r.source_records),
                "Evidence status": status,
                "What the records can support": "; ".join(supports),
                "What they cannot support": "; ".join(cannot),
            })

        with st.expander("What can we study in each zone?"):
            st.table(pd.DataFrame(readiness_rows).set_index("Zone"))
            st.caption("Coverage describes the records available for analysis. Prototype links may refer to activity elsewhere. No zone supports representative population estimates or causal impact claims.")

        z1, z2, z3 = st.columns(3)
        z1.metric("Zones with activity", f"{len(zb)}",
                  help="Zones present in the export with at least one linked record.")
        z2.metric("Top-zone share", f"{top_zone['share']:.0%}",
                  help=f"{top_zone['zone_name']} holds this share of all recorded activity.")
        z3.metric("Concentration (HHI)", f"{hhi:.2f}",
                  help="Sum of squared zone shares: 0.33 = evenly spread over 3 zones, "
                       "1.0 = one zone holds everything.")

        map_col, bar_col = st.columns([1.05, 0.95])
        with map_col:
            breakdown_cols = [c for c in [
                "listening_sessions", "perceptions", "cocreation_sessions",
                "prototypes", "events", "w4p_entities", "external_entities", "networks"]
                if c in zb.columns]
            hover = [
                f"<b>{r.zone_name}</b><br>{int(r.source_records)} records · "
                + "<br>".join(f"{c.replace('_', ' ')}: {int(getattr(r, c))}"
                              for c in breakdown_cols)
                for r in zb.itertuples()
            ]
            fig_map = go.Figure(go.Scattermap(
                lat=zb["lat"], lon=zb["lon"], mode="markers+text",
                marker=dict(size=[10 + 26 * float(s) for s in zb["share"]],
                            color=zb["source_records"], colorscale=[[0, "#bdd8df"], [1, "#248776"]],
                            showscale=True, colorbar=dict(title="source<br>records"),
                            sizemode="diameter", opacity=0.85),
                text=zb["zone_name"], textposition="top center",
                hoverinfo="text", hovertext=hover,
            ))
            fig_map.update_layout(
                template="plotly_white", height=470, margin=dict(l=8, r=8, t=24, b=8),
                title="Programme zones",
                map=dict(style=basemap("programme"), center=dict(lat=6.5, lon=-75.5), zoom=5.4),
                xaxis=dict(visible=False), yaxis=dict(visible=False),
            )
            st.plotly_chart(fig_map, width="stretch",
                            config={"displaylogo": False})

        with bar_col:
            stacked = zb.melt(
                id_vars=["zone_name"], value_vars=breakdown_cols,
                var_name="record type", value_name="records")
            stacked["record type"] = stacked["record type"].str.replace("_", " ")
            st.plotly_chart(
                px.bar(stacked, x="records", y="zone_name", color="record type",
                       orientation="h", template="plotly_white", height=470,
                       title="What each zone's activity is made of",
                       color_discrete_sequence=TYPE_PALETTE)
                .update_layout(yaxis_title="", legend_title_text=""),
                width="stretch")

        gap_lines = []
        for r in zb.itertuples():
            if r.listening_sessions == 0 and r.perceptions == 0:
                gap_lines.append(
                    f"**{r.zone_name}**: no listening sessions and no perception records - "
                    "decisions there rest on documents alone.")
            elif r.perceptions == 0:
                gap_lines.append(
                    f"**{r.zone_name}**: {int(r.listening_sessions)} listening "
                    f"session{'s' if r.listening_sessions != 1 else ''} "
                    "but no individual perception records.")
            elif r.source_records < 10:
                gap_lines.append(
                    f"**{r.zone_name}**: only {int(r.source_records)} records - "
                    "too thin for zone-level claims.")
        if gap_lines:
            st.warning("**Evidence gaps by zone**\n\n" + "\n\n".join(
                f"- {g}" for g in gap_lines))
        st.caption(
            "Zone coordinates come from the zone export (`location_json`); record "
            "counts from `analysis/zone_activity_summary.csv`. A zone with few "
            "records may be genuinely quiet *or* under-documented - the dashboard "
            "cannot tell which. The evidence-status column says what the records "
            "can support, not what the territory needs."
        )


if not public_view or public_view == "Geography":
    with st.container() if public_view else tab_z:
        render_geography()

# ════════════════════════ E · READINESS & HEALTH CHECK ═══════════════════════

def render_structure():
    st.subheader("Recorded actor structure and graph sensitivity")
    st.caption(
        "Four structural readings on the actor-level graph: "
        f"{B['actor_n']:,} organisations, networks and prototypes, "
        f"{B['actor_m']:,} actor–actor ties. Zones, themes and record types are "
        "excluded so a documentary hub cannot masquerade as an actor. The full "
        f"projection has {B['n']:,} entities and {B['m']:,} ties."
    )

    _r1, _r2, _r3, _r4 = st.columns(4)
    _r1.metric("Actors", f"{B['actor_n']:,}")
    _r2.metric("Actor–actor ties", f"{B['actor_m']:,}")
    _r3.metric("Separate clusters", f"{B['actor_components']:,}")
    _r4.metric("Unconnected actors",
               f"{int(B['actor_orphan_share'] * B['actor_n']):,}",
               help="Actors with no recorded tie to another actor.")

    _readiness_row("Recorded reach", B["actor_giant_share"], False,
                   "Share of actors inside the single largest connected cluster - "
                   "how much of the actor network can reach everything else.")
    _readiness_row("Recorded redundancy", B["actor_redundancy"], False,
                   "Share of actors with at least two actor ties - having a backup "
                   "connection if one partner drops.")
    _readiness_row("Articulation share", B["actor_fragility"], True,
                   "Share of actors that are single points of failure: removing "
                   "them disconnects part of the actor network.")
    _readiness_row("Degree concentration", B["actor_centralization"], True,
                   "Freeman centralization of degree on the actor graph: 0 = evenly "
                   "connected, 1 = everything routes through one actor.")

    # What each reading means - stated in full, not hidden behind a tooltip.
    st.markdown("**What each reading means**")
    st.markdown(
        "| Reading | What it says, in plain words | Direction |\n"
        "|---|---|---|\n"
        "| **Reach** | Share of actors inside the single largest connected "
        "cluster - how much of the actor network can reach everything else. | Descriptive |\n"
        "| **Redundancy** | Share of actors with at least two actor ties - a backup "
        "connection if one partner drops. | Descriptive |\n"
        "| **Fragility** | Share of actors that are single points of failure: "
        "removing them disconnects part of the actor network. | Descriptive |\n"
        "| **Hub-dependence** | Freeman degree centralization on the actor graph: "
        "0 = evenly connected, 1 = everything routes through one actor. | Descriptive |\n"
    )
    st.caption(
        "The actor graph keeps external organisations, programme entities, networks "
        "and prototypes. Zones, themes, sessions and other record types are "
        "documentary nodes, not actors."
    )

    t_drop = 1 - B["actor_targeted"][-1]
    r_drop = 1 - B["actor_randomised"][-1]
    overall = float(np.mean([B["actor_giant_share"], B["actor_redundancy"],
                             1 - B["actor_fragility"],
                             1 - B["actor_centralization"]]))
    with st.expander("Legacy descriptive composite (not a governance criterion)"):
        st.metric("Composite", f"{overall:.2f}")
        st.caption(
            "Mean of the four readings. It summarises the recorded actor structure "
            "only - it is not a readiness rating of organisations, a prediction of "
            "results, or a funding criterion. It does not capture bridge dependence; "
            "the stress test below does."
        )

    # Rule-based recommended actions (same philosophy as the K-Tool health tab).
    actions = []
    bridges = B["actor_bridges"]
    if len(bridges):
        top3 = " · ".join(bridges["Entity"].head(3))
        actions.append(
            f"The actor network is bridge-dependent: targeted loss of the top 30% "
            f"removes {t_drop:.0%} of the main actor cluster versus {r_drop:.0%} at "
            f"random. Investigate whether these documentary bridges reflect operational dependencies: {top3}.")
    if B["actor_giant_share"] < 0.75:
        actions.append(
            f"{(1 - B['actor_giant_share']):.0%} of actors sit outside the main "
            "cluster - investigate whether the missing documentary connections reflect a real coordination gap.")
    if B["actor_centralization"] > 0.45 and len(bridges):
        actions.append(
            f"Actors route through '{bridges.iloc[0]['Entity']}' more than any other "
            "node in recorded co-appearance; investigate whether this corresponds to a delivery dependency.")
    try:
        zb = _zone_bundle(fingerprint(ZONES_P), fingerprint(ZSUM_P))
        if len(zb) > 1:
            shares = zb["source_records"] / zb["source_records"].sum()
            if shares.max() > 0.7:
                top_zone = zb.loc[shares.idxmax(), "zone_name"]
                actions.append(f"{shares.max():.0%} of recorded activity sits in "
                               f"{top_zone} - investigate recording coverage before interpreting "
                               "the programme footprint.")
    except (OSError, pd.errors.ParserError, json.JSONDecodeError):
        pass
    actions.append("These numbers read saved artifacts only - re-run the overview "
                   "after each API export.")
    st.markdown("**Questions suggested by the recorded structure**")
    for i, a in enumerate(actions, 1):
        st.write(f"{i}. {a}")

    with st.expander("How each reading is computed"):
        st.markdown(
            "- **Reach** = size of the largest connected component ÷ all actors.\n"
            "- **Redundancy** = share of actors with degree ≥ 2 on the actor graph.\n"
            "- **Fragility** = share of actor articulation points (removing them "
            "disconnects the actor graph).\n"
            "- **Hub-dependence** = Freeman degree centralization on the actor graph: "
            "Σ(max degree − degree) ÷ ((n−1)(n−2)).\n"
            "- The actor graph keeps external entities, programme entities, networks "
            "and prototypes; two actors are tied when they co-appear in a source "
            "record. Zones, themes and other record types are excluded.\n"
            "- The full projection (zones, themes and all record types included) is "
            "what the full-map tab shows. Projected ties are co-appearance in source "
            "records, so these readings describe the *recorded* structure."
        )

    st.markdown("---")
    st.subheader("Recorded-graph sensitivity to node removal")
    st.caption(
        "Actor-level stress test: remove the 30% most bridging actors (by "
        "betweenness) versus 30% chosen at random, and watch the main actor cluster. "
        f"{B['actor_n']:,} actors · {B['actor_m']:,} actor–actor ties · random line "
        "averaged over 15 seeded trials. A per-zone version is not shown: Bogotá (10 "
        "records) and Cartagena (3) are too thin for network-level claims; the Zones "
        "tab states what each zone can support."
    )

    h1, h2, h3 = st.columns(3)
    h1.metric("Hit to main actor cluster (targeted)", f"{t_drop:.0%}",
              help="Main-cluster shrinkage after removing the 30% most bridging actors.")
    h2.metric("Hit to main actor cluster (random)", f"{r_drop:.0%}",
              help="Same removal share, chosen at random (average of 15 runs).")
    h3.metric("Single points of failure", len(B["actor_articulations"]),
              help="Actors whose removal disconnects part of the actor network.")
    if t_drop > r_drop + 0.15:
        st.error("The actor network leans on a few bridges: losing them hurts far more "
                 "than losing the same number of random actors.")
    elif t_drop > r_drop + 0.05:
        st.warning("Bridges matter more than average actors, as expected - but the "
                   "gap is manageable. Back up the top connectors.")
    else:
        st.info("Loss is roughly even under targeted and random removal - the "
                "structure has no critical few to lose.")

    decay = pd.DataFrame({
        "share of actors removed (%)": [f * 100 for f in B["actor_fracs"]],
        "targeted removal": B["actor_targeted"],
        "random removal (mean of 15)": B["actor_randomised"],
    })
    decay_long = decay.melt(id_vars="share of actors removed (%)",
                            var_name="scenario", value_name="main cluster remaining")
    st.plotly_chart(
        px.line(decay_long, x="share of actors removed (%)",
                y="main cluster remaining", color="scenario",
                color_discrete_map={"targeted removal": "#de627b",
                                    "random removal (mean of 15)": "#315d7e"},
                template="plotly_white", height=340,
                title="How the main actor cluster holds up")
        .update_layout(yaxis_range=[-0.02, 1.02], legend_title_text="",
                       yaxis_title="share of actors still in the main cluster"),
        width="stretch")

    if len(bridges):
        st.markdown("**Priority: the actors that hold the actor network together**")
        st.dataframe(
            bridges.assign(Betweenness=lambda d: d["Betweenness"].round(4)),
            width="stretch", hide_index=True,
            column_config={
                "Single point of failure": st.column_config.TextColumn(width="small")})
        st.caption(
            "Ranked by betweenness: many shortest paths pass through these actors. "
            "A high-betweenness actor is a concentration risk, not necessarily a "
            f"single point of failure. The actor graph has {B['actor_components']} "
            "clusters before removal; a higher 'Clusters if removed' value would "
            "mark a single point of failure. Check with the programme team whether "
            "the relationship exists off-record before acting on it.")
    else:
        st.info("No actor bridges in the current actor graph.")

    st.markdown("---")
    st.subheader("Cross-zone brokers - who appears in more than one zone?")
    st.caption(
        "Actors named in source records tagged with more than one zone. This is a "
        "documentation-structure reading: a national organisation can appear in "
        "several zone records without operating in all of them."
    )
    brokers = _cross_zone_brokers(nodes_all, B["edges"])
    if brokers.empty:
        st.info("No actor in the current projection is linked to more than one zone.")
    else:
        b1, b2, b3 = st.columns(3)
        b1.metric("Actors in ≥2 zones", f"{len(brokers):,}")
        b2.metric("Actors in all 3 zones",
                  f"{int((brokers['Zone count'] == 3).sum()):,}")
        b3.metric("Networks in all 3 zones",
                  f"{int(((brokers['Type'] == 'network') & (brokers['Zone count'] == 3)).sum()):,}")
        st.dataframe(
            brokers.head(15), width="stretch", hide_index=True,
            column_config={
                "Entity": st.column_config.TextColumn(width="large"),
                "Zones": st.column_config.TextColumn(width="medium"),
            })
        if len(brokers) > 15:
            st.caption(f"Showing the 15 strongest of {len(brokers)} brokers, "
                       "ranked by zone count and documented links.")
        st.caption(
            "A broker is an entity named in records tagged with more than one zone. "
            "It may be a genuinely multi-zone actor, a national organisation with a "
            "local presence, or a record that lists several zones. Verify before "
            "treating it as operational reach or collaboration."
        )


if not public_view or public_view == "Structure":
    with st.container() if public_view else tab_eh:
        render_structure()

# ═══════════════════════════ GOVERNANCE GRAPH ════════════════════════════════

def render_governance():
    st.subheader("Who is in the ecosystem? - governance graph")
    st.caption(
        "The governance view (01_governance): organisations, the programme's own "
        "entities, the networks and the zones - the ecosystem's documented shape "
        "before any territory or pipeline question."
    )
    gv = _view_bundle(
        "01_governance",
        fingerprint(ANALYSIS / "01_governance_projection_nodes.csv"),
        fingerprint(ANALYSIS / "01_governance_projection_edges.csv"),
    )
    _draw_view(
        gv, key="eco_gv",
        caption="Each line = at least one source record naming both actors. "
                "A tie is *co-appearance in the same source records* - not proof "
                "of collaboration, influence, or impact. Node size = number of "
                "documented ties, never importance.",
    )
    nvc = gv["nodes"]["node_type"].value_counts()
    org_ids = set(gv["nodes"].loc[gv["nodes"]["node_type"].isin(
        ["external_entity", "w4p_entity", "network"]), "Id"])
    org_deg = pd.Series({i: gv["deg"].get(i, 0) for i in org_ids})
    top5_share = (float(org_deg.nlargest(5).sum() / org_deg.sum())
                  if org_deg.sum() else 0.0)
    st.markdown("**What this view says (computed from the export)**")
    st.markdown(
        f"- **{len(gv['nodes'])} actors**: {int(nvc.get('external_entity', 0))} external "
        f"organisations, {int(nvc.get('w4p_entity', 0))} programme entities, "
        f"{int(nvc.get('network', 0))} networks, {int(nvc.get('zone', 0))} zones.\n"
        f"- **{len(gv['edges'])} documented ties**; the five most-tied organisations "
        f"hold {top5_share:.0%} of all organisation ties.\n"
        f"- The graph falls into {gv['components']} connected piece(s) - pieces are "
        "documentary, not political boundaries."
    )
    st.caption(
        "Prominence here is documentation prominence. Absence of a tie means "
        "'not recorded together', not 'no relationship'."
    )


if not public_view or public_view == "Governance":
    with st.container() if public_view else tab_gv:
        render_governance()

# ═══════════════════════════ PROTOTYPE GRAPH ═════════════════════════════════

def render_initiatives():
    st.subheader("What is being prototyped? - pipeline board")
    st.caption(
        "The pipeline view (04_prototyping): prototypes and the themes, goals, "
        "networks and territory they are documented against. A board and an "
        "incidence matrix replace the force layout - the question is what is "
        "being built and with whom, not which node sits near which."
    )
    pt = _prototype_bundle(
        fingerprint(ANALYSIS / "04_prototyping_projection_nodes.csv"),
        fingerprint(ANALYSIS / "04_prototyping_projection_edges.csv"),
    )
    ptab = pt["table"]
    network_names = sorted({n for ns in ptab["networks"] for n in ns})
    zone_names = sorted({z for zs in ptab["zones"] for z in zs})
    no_net = int((ptab["networks"].map(len) == 0).sum())
    no_theme = int((ptab["themes"].map(len) == 0).sum())
    no_sdg = int((ptab["sdgs"].map(len) == 0).sum())
    sdg_count = len({s for ss in ptab["sdgs"] for s in ss})

    st.markdown("**What this view says (computed from the export)**")
    st.markdown(
        f"- **{len(ptab)} prototypes** documented against **{len(network_names)} networks**, "
        f"**{len(pt['themes'])} themes** and **{sdg_count} SDGs**.\n"
        f"- **{no_net} prototype{'s' if no_net != 1 else ''}** with no network "
        f"named in the record; **{no_theme}** with no theme link; "
        f"**{no_sdg}** with no SDG link.\n"
        f"- The documented pipeline sits in **{', '.join(zone_names) or 'no zone'}**."
    )
    st.caption(
        "Network = the implementing network named in the prototype record. "
        "'Unassigned' means no network was named - a documentation gap, not proof "
        "that nobody is implementing the prototype."
    )

    st.markdown("**Pipeline board**")
    groups = sorted(set(ptab["network_group"]) - {"Unassigned", "Multiple networks"})
    if "Multiple networks" in set(ptab["network_group"]):
        groups.append("Multiple networks")
    if "Unassigned" in set(ptab["network_group"]):
        groups.append("Unassigned")

    for start in range(0, len(groups), 2):
        cols = st.columns(2)
        for col, group in zip(cols, groups[start:start + 2]):
            with col:
                sub = ptab[ptab["network_group"].eq(group)].sort_values("prototype")
                st.markdown(f"**{group}**")
                st.caption(f"{len(sub)} prototype{'s' if len(sub) != 1 else ''}")
                for _, r in sub.iterrows():
                    with st.container(border=True):
                        st.markdown(f"**{r['prototype']}**")
                        st.caption(
                            f"{', '.join(r['zones']) or 'No zone'} · "
                            f"{int(r['links'])} documented links")
                        st.markdown(
                            f"**Themes** · {', '.join(r['themes']) if r['themes'] else '—'}")
                        st.markdown(
                            f"**SDGs** · {', '.join(r['sdgs']) if r['sdgs'] else '—'}")
                        if len(r["networks"]) > 1:
                            st.caption("Also linked to: " + ", ".join(r["networks"][1:]))

    st.markdown("**Prototype × theme incidence**")
    st.caption(
        "A filled cell means the prototype record names that theme. It is an "
        "alignment label, not evidence that the prototype addresses the theme effectively."
    )
    st.plotly_chart(
        _heatmap(
            pt["matrix"], x_title="Theme", y_title="Prototype",
            value_title="Documented link", binary=True),
        width="stretch", config={"displaylogo": False},
    )
    st.caption(
        "Goal links are alignment labels the programme wrote into its records, not "
        "verified contribution. A single-zone pipeline is an operational and "
        "documentation fact, not a performance judgement."
    )


if not public_view or public_view == "Initiatives":
    with st.container() if public_view else tab_pt:
        render_initiatives()

# ═══════════════════════════ EVALUATION GRAPH ════════════════════════════════

def render_evaluation():
    st.subheader("What is measured, and linked to what? - measurement coverage")
    st.caption(
        "The evaluation view (05_evaluation): KPI periods, prototypes and the "
        "implementing networks. The matrix shows which prototype-network pairs "
        "share a KPI period; fragmentation is the finding, not a score."
    )
    ev = _evaluation_bundle(
        fingerprint(ANALYSIS / "05_evaluation_projection_nodes.csv"),
        fingerprint(ANALYSIS / "05_evaluation_projection_edges.csv"),
        fingerprint(ANALYSIS / "04_prototyping_projection_nodes.csv"),
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("KPI periods", ev["kpi_total"])
    m2.metric("Prototypes in view", len(ev["matrix"].index))
    m3.metric("Networks in view", len(ev["matrix"].columns))
    m4.metric("KPI–prototype links", ev["kpi_proto_links"])

    st.markdown("**What this view says (computed from the loaded export)**")
    st.markdown(
        f"- **{ev['kpi_with_proto']} of {ev['kpi_total']} KPI periods** name at least "
        f"one prototype; **{ev['kpi_without_proto']}** name none.\n"
        f"- **{ev['net_no_kpi']} of {len(ev['matrix'].columns)} networks** have no "
        "KPI period linked to a prototype.\n"
        f"- **{ev['proto_no_kpi_all']} of {ev['proto_total']} prototypes** in the "
        "pipeline view have no KPI period in this view.\n"
        f"- The records form **{ev['components']} separate groups** - the groups "
        "split along implementing networks."
    )
    st.caption(
        "A cell counts KPI periods that name both the prototype and the network in "
        "the same record. Zero means *not linked in the records*, not unmeasured."
    )

    st.markdown("**Measurement coverage matrix**")
    st.plotly_chart(
        _heatmap(
            ev["matrix"], x_title="Network", y_title="Prototype",
            value_title="KPI periods", binary=False),
        width="stretch", config={"displaylogo": False},
    )

    left, right = st.columns([1.1, 0.9])
    with left:
        st.markdown("**KPI periods with no prototype attached**")
        st.dataframe(ev["no_proto"], width="stretch", hide_index=True)
        st.caption(
            "These periods carry measurement activity but no prototype is named in "
            "the same record. That is a linkage gap, not evidence that nothing is measured."
        )
    with right:
        st.markdown("**Coverage by network**")
        st.dataframe(ev["net_coverage"], width="stretch", hide_index=True)

    with st.expander("KPI periods that do name a prototype"):
        wp = ev["kpi_df"][ev["kpi_df"]["Prototypes"].map(bool)].copy()
        wp["Prototypes"] = wp["Prototypes"].map(lambda x: ", ".join(x))
        wp["Networks"] = wp["Networks"].map(lambda x: ", ".join(x) or "No network")
        st.dataframe(wp, width="stretch", hide_index=True)

    st.caption(
        "This describes how measurement is linked to ventures in the source records - "
        "a measurement-linkage finding, not a statement about how well any venture or "
        "network performs. Absent links may exist outside the records."
    )


if not public_view or public_view == "Evaluation":
    with st.container() if public_view else tab_ev:
        render_evaluation()

# ════════════════════════════ LISTENING GRAPH ════════════════════════════════

def render_sessions():
    st.subheader("What is the programme hearing? - listening coverage")
    st.caption(
        "The listening layer (02_listening): sessions, recorded attendance, the "
        "individual perception records, and the themes they were heard under. "
        "Coverage tables replace the force layout because the question is who and "
        "what was reached, not which node sits near which."
    )
    ls = _listening_bundle(
        fingerprint(ROOT / "raw" / "session-listenings.json"),
        fingerprint(ROOT / "raw" / "perceptions.json"),
        fingerprint(ZSUM_P),
    )
    sdf, pdf, zdf = ls["sessions"], ls["perceptions"], ls["zones"]

    st.markdown(
        f"**{len(sdf)} listening sessions · "
        f"{int(sdf['attendance'].fillna(0).sum()):,} recorded attendances · "
        f"{len(pdf)} individual perception records · {ls['all_themes']} themes.**"
    )
    st.caption(
        "Attendance counts are not unique people; a person can attend more than one "
        "session. Perception records are purposive voices, not a representative sample."
    )

    st.markdown("**Traceability funnel**")
    st.dataframe(
        ls["funnel"], width="stretch", hide_index=True,
        column_config={"What it is": st.column_config.TextColumn(width="large")})
    st.caption(
        "The units change between stages: attendances are not unique people, and "
        "perception records are not a response rate. Read this as a traceability "
        "chain, not a conversion funnel."
    )

    st.markdown("**Coverage by zone**")
    st.dataframe(zdf, width="stretch", hide_index=True)
    st.caption(
        "Sessions = listening records; attendances = the totals recorded in those "
        "sessions; perception records = individual voices. Themes = distinct themes "
        "coded in the zone across sessions and records."
    )

    st.markdown("**Theme prevalence**")
    show = ls["themes"].head(12).copy()
    show["% of sessions"] = (
        (show["% of sessions"] * 100).round(0).astype(int).astype(str) + "%")
    show["% of perceptions"] = (
        (show["% of perceptions"] * 100).round(0).astype(int).astype(str) + "%")
    st.dataframe(show, width="stretch", hide_index=True)
    st.caption(
        f"Top 12 of {len(ls['themes'])} themes by session count. Denominators: "
        f"{len(sdf)} sessions and {len(pdf)} perception records. A theme can appear "
        "in a session and in individual records; the two counts are not additive."
    )

    st.markdown("**Network × theme coverage (top 12 themes)**")
    st.plotly_chart(
        _heatmap(
            ls["net_matrix"], x_title="Theme", y_title="Network",
            value_title="Sessions", binary=False, height=390),
        width="stretch", config={"displaylogo": False},
    )
    st.caption(
        "A cell counts sessions where the network and theme co-occur. Zero means "
        "not recorded together, not that the network never heard the theme."
    )

    gap_lines = []
    for _, r in zdf.iterrows():
        if r["Sessions"] == 0 and r["Perception records"] == 0:
            gap_lines.append(
                f"**{r['Zone']}**: no listening sessions and no perception records.")
        elif r["Perception records"] == 0:
            gap_lines.append(
                f"**{r['Zone']}**: {int(r['Sessions'])} listening "
                f"session{'s' if r['Sessions'] != 1 else ''} but no "
                "individual perception records.")

    n_no_zone = int(sdf["zone"].eq("No zone").sum())
    if n_no_zone:
        gap_lines.append(
            f"**{n_no_zone} session{'s' if n_no_zone != 1 else ''}** "
            f"{'have' if n_no_zone != 1 else 'has'} no zone attached.")
    n_no_att = int(sdf["attendance"].isna().sum())
    if n_no_att:
        gap_lines.append(
            f"**{n_no_att} session{'s' if n_no_att != 1 else ''}** "
            f"{'have' if n_no_att != 1 else 'has'} no recorded attendance total.")
    attendance_total = int(sdf["attendance"].fillna(0).sum())
    if attendance_total and len(pdf):
        gap_lines.append(
            f"**{len(pdf)} individual records against {attendance_total:,} recorded "
            "attendances** - the units differ, so this is a traceability gap, not a "
            "response rate."
        )
    if gap_lines:
        st.warning("**Coverage gaps**\n\n" + "\n\n".join(f"- {g}" for g in gap_lines))

    st.caption(
        "Source: `raw/session-listenings.json` and `raw/perceptions.json`. Session "
        "names, perception text and personal names are not rendered here."
    )


if not public_view or public_view == "Sessions":
    with st.container() if public_view else tab_ls:
        render_sessions()

# ═══════════════════════════ CO-CREATION GRAPH ═══════════════════════════════

def render_co_creation():
    st.subheader("Who co-designs? - co-creation graph")
    st.caption(
        "The co-creation view (03_cocreation): design sessions, the organisations "
        "around the table, and the themes they worked on - the programme's "
        "documented design reach."
    )
    co = _view_bundle(
        "03_cocreation",
        fingerprint(ANALYSIS / "03_cocreation_projection_nodes.csv"),
        fingerprint(ANALYSIS / "03_cocreation_projection_edges.csv"),
    )
    _draw_view(
        co, key="eco_co",
        caption="Each line = a source record naming both actors in the same "
                "co-creation context. Presence in a record - not influence over "
                "decisions. Node size = number of documented ties.",
    )
    cvc = co["nodes"]["node_type"].value_counts()
    st.markdown("**What this view says (computed from the export)**")
    st.markdown(
        f"- **{int(cvc.get('cocreation_session', 0))} co-creation sessions** across "
        f"{len(co['edges'])} documented ties.\n"
        f"- **{int(co['nodes']['node_type'].isin(['external_entity', 'w4p_entity']).sum())} "
        "organisations** (external + programme) appear in co-creation records.\n"
        f"- {int(cvc.get('topic', 0))} themes were worked on."
    )
    st.caption(
        "Co-creation reach is documentation reach: who is named in the records of "
        "design sessions."
    )


if not public_view or public_view == "Co-creation":
    with st.container() if public_view else tab_co:
        render_co_creation()

# ═══════════════════════ FULL ECOSYSTEM MAP (LAST) ═══════════════════════════

def render_full_network():
    st.subheader("Full ecosystem - everything mapped")
    st.caption(
        "The complete projection: every recorded actor in one picture. This is "
        "the hardest view to read - the tabs above answer one question each; "
        "this one shows everything at once. Drag nodes to test how the network "
        "reacts · scroll to zoom · hover for details. Positions come from one "
        "seeded layout and stay fixed between renders (drag a node and it "
        "stays where you put it): distance and cluster position are display "
        "aids, not measured closeness or importance."
    )

    c1, c2, c3 = st.columns([1.3, 1, 1])
    all_types = sorted(nodes_all["node_type"].unique())
    with c1:
        sel_types = st.multiselect(
            "Entity types shown", all_types, default=all_types, key="eb_types",
            help="Display filter only - the readiness and health numbers always "
                 "describe the full ecosystem.",
        )
    with c2:
        colour_by = st.radio(
            "Colour nodes by", ["Entity type", "Bridging importance"],
            horizontal=True, key="eb_colour",
            help="Bridging importance = betweenness centrality tiers on the full graph.",
        )
    with c3:
        max_degree_cap = int(nodes_all["degree"].max()) if len(nodes_all) else 0
        min_links = st.slider(
            "Hide nodes with fewer than N links", 0, min(max_degree_cap, 30), 0, key="eb_mindeg",
            help="A readability filter. Raising it hides the ecosystem's periphery - "
                 "small actors are part of the picture too.",
        )

    show_ids = set(nodes_all.loc[nodes_all["node_type"].isin(sel_types), "Id"])
    edges_view = B["dedup"][
        B["dedup"]["Source"].isin(show_ids) & B["dedup"]["Target"].isin(show_ids)
        & (B["dedup"]["Source"] != B["dedup"]["Target"])]
    deg_map = dict(graph.degree())
    if min_links:
        keep = {i for i in show_ids if deg_map.get(i, 0) >= min_links}
        edges_view = edges_view[edges_view["Source"].isin(keep) & edges_view["Target"].isin(keep)]
        keep = set(edges_view["Source"]) | set(edges_view["Target"])
    else:
        keep = show_ids

    view = nodes_all[nodes_all["Id"].isin(keep)].copy()

    if view.empty or edges_view.empty:
        st.info("No links match these display filters - lower the degree floor or include more entity types.")
    else:
        # ---- build the interactive graph (seeded positions, physics off) ---
        btw = B["betweenness"]
        pos = B["pos"]

        def _node_colour(row) -> str:
            if colour_by == "Bridging importance":
                b = btw.get(row.Id, 0.0)
                if b >= top_cut:
                    return BRIDGE_COLORS["top 10%"]
                if b >= 0.01:
                    return BRIDGE_COLORS["middle"]
                return BRIDGE_COLORS["low"]
            return TYPE_PALETTE[all_types.index(row.node_type) % len(TYPE_PALETTE)]

        net = Network(
            height="660px", width="100%", bgcolor="#ffffff", font_color="#18282d",
            directed=False, notebook=True, cdn_resources="in_line",
            select_menu=False, filter_menu=False,
        )
        net.set_options(json.dumps({
            "nodes": {
                "borderWidth": 1, "borderWidthSelected": 2,
                "font": {"size": 13, "face": "SpaceGrotesk, sans-serif"},
            },
            "edges": {
                "color": "rgba(91, 86, 66, 0.30)",
                "smooth": {"type": "continuous"},
                "hoverWidth": 1.6,
            },
            # Layout is computed once (networkx, seeded) and PINNED here -
            # no physics, so the map never jiggles or re-shuffles between
            # renders; dragging still works and stuck positions are kept.
            "physics": {"enabled": False},
            "interaction": {
                "hover": True, "tooltipDelay": 120,
                "hideEdgesOnDrag": True, "navigationButtons": False,
            },
        }, indent=None))

        top_cut = (sorted(btw.values(), reverse=True)[min(9, len(btw) - 1)]
                   if btw else 0.0)

        for row in view.itertuples():
            label = (row.Label or row.Id)
            short = (label[:36] + "…") if len(label) > 36 else label
            px_, py_ = pos.get(row.Id, (0.0, 0.0))
            net.add_node(
                row.Id, label=short, title=(
                    f"<b>{label}</b><br>{row.node_type}"
                    f"<br>links: {deg_map.get(row.Id, 0)}"
                    f"<br>betweenness: {btw.get(row.Id, 0.0):.3f}"),
                color=_node_colour(row),
                size=5.5 + 2.4 * float(np.sqrt(min(deg_map.get(row.Id, 0), 80))),
                x=250.0 * float(px_), y=250.0 * float(py_),
            )
        for row in edges_view.itertuples():
            net.add_edge(row.Source, row.Target,
                         width=0.6 + 0.9 * float(np.log1p(int(row.support))),
                         title=(f"{int(row.support)} shared record(s)"
                                f"<br>{row.record_types}"))

        st.iframe(offline_graph_html(net), height=690)

        legend = ("**Colours** - " + ("bridging tiers: "
                  + " · ".join(f"<span style='color:{BRIDGE_COLORS[k]}'>●</span> {k}"
                               for k in ("top 10%", "middle", "low"))
                  + " (top betweenness bridges hold the map together)"
                  if colour_by == "Bridging importance" else
                  " · ".join(
                      f"<span style='color:{TYPE_PALETTE[i % len(TYPE_PALETTE)]}'>●</span> "
                      f"{t.replace('_', ' ')}"
                      for i, t in enumerate(all_types))))
        st.markdown(legend, unsafe_allow_html=True)
        st.caption(
            f"{len(view):,} of {B['n']:,} entities · {len(edges_view):,} derived ties "
            f"(thicker = more source records shared). Edge hover shows which record "
            "types generated the tie. A tie is *co-appearance in the same source "
            "records* - not proof of collaboration, influence, or impact."
        )

        # ---- node inspector (click-free, keyboard/screen-reader friendly) ----
        with st.container(border=True):
            st.markdown("**Inspect an entity**")
            opts = view.sort_values("degree", ascending=False)
            lbl = {r.Id: f"{(r.Label or r.Id)[:80]} · {r.node_type} · {r.Id}"
                   for r in opts.itertuples()}
            pick = st.selectbox("Entity", opts["Id"].tolist(),
                                format_func=lambda i: lbl.get(i, i), key="eb_pick")
            if pick:
                nb = [(n, deg_map.get(n, 0)) for n in graph.neighbors(pick)]
                nb = sorted(nb, key=lambda x: -x[1])[:15]
                nb_view = view[view["Id"].isin([i for i, _ in nb])][["Label", "node_type", "Id"]]
                m1, m2, m3 = st.columns(3)
                m1.metric("Links", deg_map.get(pick, 0))
                m2.metric("Betweenness", f"{btw.get(pick, 0.0):.3f}",
                          help="Share of shortest paths passing through this entity.")
                m3.metric("Single point of failure", "yes" if pick in set(
                    nx.articulation_points(graph)) else "no")
                st.dataframe(nb_view, hide_index=True, width="stretch")


if not public_view or public_view == "Full network":
    with st.container() if public_view else tab_fm:
        render_full_network()

# ─────────────────────────────────────────────────────────────────────────────
# Navigation helpers + notes
# ─────────────────────────────────────────────────────────────────────────────
if not public_view:
    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        _page_link("app_pages/network_visualization.py",
                   label="Observed-incidence view of the same data",
                   icon=":material/hub:")
    with nav2:
        _page_link("app.py", label="Trace any actor to its source records",
                   icon=":material/query_stats:")
    with nav3:
        _page_link("app_pages/how_to_trust.py",
                   label="How to trust this dashboard", icon=":material/fact_check:")

    with st.expander("Data and interpretation notes"):
        st.markdown(
            "- **Source files**: `analysis/ecosystem_hypergraph_projection_{nodes,edges}.csv`, "
            "`analysis/zone_activity_summary.csv`, `processed/zones.csv`, the purpose-built "
            "views `analysis/0{1..5}_*_projection_{nodes,edges}.csv`, and "
            "`raw/session-listenings.json` plus `raw/perceptions.json` for listening "
            "coverage. Nothing is computed from live API calls; re-run the build "
            "scripts to refresh.\n"
            "- **Derived ties**: each line in a graph summarises one or more source records "
            "in which both entities appear. It is not a measured interaction, a funding "
            "flow, or a causal link.\n"
            "- **Matrices and boards**: a filled cell or a card means the source record "
            "names both items. It does not measure effectiveness, performance, or "
            "contribution.\n"
            "- **Listening coverage**: counts sessions, attendance totals and themes; no "
            "session names, perception text, or personal names are rendered.\n"
            "- **Names**: two real personal names exist in the raw export and are redacted "
            "here; the source files still contain them (open item in "
            "`MODEL_ASSUMPTIONS.md`).\n"
            "- **Layout**: the seeded layout is a display aid. Node position, distance and "
            "cluster membership on screen carry no substantive meaning; size and colour "
            "encode the named data attribute only.\n"
            "- **Readiness scores** are structural summaries of the recorded network, not "
            "ratings of organisations and not predictions of programme results.")


    # Added temporal study within the original Mapping module; existing tabs remain intact.
if not public_view:
    with tab_time:
        if tab_time.open:
            import runpy
            runpy.run_path(str(ROOT / "app_pages" / "mapping.py"), init_globals={"EMBEDDED": True})
