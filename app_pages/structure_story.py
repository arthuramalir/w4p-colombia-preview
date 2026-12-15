"""Structure & story — one focus at a time: where it sits in the recorded
network, and what the records actually say about it.

Built for a government/investment reader: pick a zone, a programme network, an
issue, or a claim community and see (1) that focus highlighted inside the full
ecosystem projection and (2) the claims extracted from the source records that
the highlight is made of, in 2-D claim space with representative quotes that
keep their provenance.

Everything comes from saved exports: analysis/ecosystem_hypergraph_*,
analysis/claims_index.csv (via embeddings/), embeddings/views/_umap2d.npy and
community_assignments.csv. Highlights are co-presence and tagged text — never
collaboration, influence, impact, or a score. See the notes section.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pyvis.network import Network

from file_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis"
EMBED = ANALYSIS / "embeddings"
VIEWS = EMBED / "views"

# Same redaction contract as app.py: two real names exist in the raw export
# and can reach any rendered text. Never render them.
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


# Same as ecosystem_brief.py: drop pyvis's two jsdelivr menu tags (select and
# filter menus are off here) so the inlined graph renders with no network
# access at all. Targets tags by URL only — never the inlined vis source.
_CDN_TAG = re.compile(
    r'<(?:link|script)\b[^>]*https://cdn\.jsdelivr\.net[^>]*?(?:/>|>\s*</script>)'
)


def offline_graph_html(net) -> str:
    """Render a PyVis Network as one fully self-contained HTML string."""
    return _CDN_TAG.sub("", net.generate_html(notebook=True))


FOCUS_COLOR = "#de627b"
CONTEXT_COLOR = "rgba(148, 163, 184, 0.38)"
FOCUS_EDGE = "rgba(187, 90, 56, 0.55)"
CONTEXT_EDGE = "rgba(91, 86, 66, 0.10)"
POLARITY_COLORS = {"positive": "#248776", "neutral": "#7d6b4f", "negative": "#a33f2b"}

FOCUS_KINDS = ["Zone", "Network", "Issue", "Community"]

FILES = [
    ANALYSIS / "ecosystem_hypergraph_projection_nodes.csv",
    ANALYSIS / "ecosystem_hypergraph_projection_edges.csv",
    ANALYSIS / "ecosystem_hypergraph_bipartite_nodes.csv",
    ANALYSIS / "ecosystem_hypergraph_bipartite_edges.csv",
    EMBED / "claims_index.csv",
    VIEWS / "_umap2d.npy",
    VIEWS / "community_assignments.csv",
]


def _norm_record(value) -> str:
    """source_record_id / hyperedge-id tail → one comparable string."""
    try:
        return str(int(float(value)))
    except (TypeError, ValueError):
        return str(value)


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode."""
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} — open from the app's navigation menu.")


@st.cache_data(show_spinner=False)
def _bundle(*_fps: str) -> dict:
    """Projection (display) + incidence (focus derivation) + claim space."""
    pn = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_projection_nodes.csv")
    pe = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_projection_edges.csv")
    bn = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_bipartite_nodes.csv")
    be = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_bipartite_edges.csv")

    for df, idc, other in ((pn, "Id", "Label"), (bn, "Id", "Label")):
        df[idc] = df[idc].astype(str)
        df["Label"] = df[other].fillna("").astype(str) if other in df else ""
        df["node_type"] = df["node_type"].fillna("unknown").astype(str)
    pe["Source"], pe["Target"] = pe["Source"].astype(str), pe["Target"].astype(str)
    be["Source"], be["Target"] = be["Source"].astype(str), be["Target"].astype(str)

    # Duplicate projected pairs collapse into one edge with a support count.
    pair_key = pe.apply(lambda r: tuple(sorted((r["Source"], r["Target"]))), axis=1)
    pe = pe.assign(_k=pair_key)
    support = pe.groupby("_k")["hyperedge_id"].nunique() if "hyperedge_id" in pe \
        else pe.groupby("_k").size()
    pairs = pe.drop_duplicates("_k").set_index("_k")[["Source", "Target"]].copy()
    pairs["support"] = support

    proj = nx.Graph()
    proj.add_nodes_from(pn["Id"])
    for row in pairs.itertuples():
        if row.Source != row.Target:
            proj.add_edge(row.Source, row.Target, support=int(row.support))

    bip = nx.Graph()
    bip.add_nodes_from(bn["Id"])
    bip.add_edges_from(be[["Source", "Target"]].values)
    type_of = dict(zip(bn["Id"], bn["node_type"]))
    # "hyperedge:<endpoint>:<record id>" -> its node id, keyed like claims_index.
    hyper_by_key: dict[tuple[str, str], str] = {}
    for node_id in bn.loc[bn["node_type"] == "hyperedge", "Id"]:
        parts = str(node_id).split(":", 2)
        if len(parts) == 3:
            hyper_by_key[(parts[1], _norm_record(parts[2]))] = str(node_id)

    ci = pd.read_csv(EMBED / "claims_index.csv")
    umap2 = np.load(VIEWS / "_umap2d.npy")
    comm = pd.read_csv(VIEWS / "community_assignments.csv")
    if not (len(ci) == len(umap2) == len(comm)):
        raise ValueError(
            f"claim index misaligned: ci={len(ci)} umap={len(umap2)} comm={len(comm)}"
        )
    ci = ci.copy()
    ci["x"], ci["y"] = umap2[:, 0], umap2[:, 1]
    ci["community"] = comm["community"].values
    ci["key"] = [
        (str(ep), _norm_record(rid))
        for ep, rid in zip(ci["source_endpoint"], ci["source_record_id"])
    ]
    ci["gloss_en"] = ci["gloss_en"].fillna("")
    return {
        "pn": pn, "pairs": pairs, "proj": proj, "bip": bip, "type_of": type_of,
        "hyper_by_key": hyper_by_key, "deg": dict(proj.degree()), "ci": ci,
        "n_proj": len(pn), "n_pairs": len(pairs),
    }


def bundle() -> dict:
    return _bundle(*[fingerprint(p) for p in FILES])


def derive_focus(B: dict, kind: str, value: str) -> dict:
    """Focus -> highlighted projection entities + claims from its records.

    Zone/Network: the focus node, everything sharing a source record with it,
    and the claims extracted from those records.
    Issue/Community: the claims carrying that tag, the records they come from,
    and the entities appearing in those records.
    """
    ci = B["ci"]
    if kind in ("Zone", "Network"):
        node_type = "zone" if kind == "Zone" else "network"
        match = B["pn"][(B["pn"]["node_type"] == node_type) & (B["pn"]["Label"] == value)]
        if match.empty:
            return {"entities": set(), "claims": ci.iloc[0:0], "records": 0,
                    "records_mapped": 0, "focus_id": "",
                    "map_note": f"No {node_type} node labelled {value!r} in the projection.",
                    "story_note": ""}
        focus_id = str(match["Id"].iloc[0])
        entities = {focus_id} | set(B["proj"].neighbors(focus_id))
        records = {n for n in B["bip"].neighbors(focus_id)
                   if B["type_of"].get(n) == "hyperedge"}
        keys = set()
        for record in records:
            parts = record.split(":", 2)
            if len(parts) == 3:
                keys.add((parts[1], _norm_record(parts[2])))
        claims = ci[ci["key"].isin(keys)]
        return {
            "entities": entities, "claims": claims,
            "records": len(records), "records_mapped": len(keys),
            "focus_id": focus_id,
            "map_note": (f"Highlighted: {value} and every entity that shares at least "
                         "one source record with it. Co-presence in records — not "
                         "collaboration, influence, or an intervention pathway."),
            "story_note": (f"Claims extracted from the {len(records)} source records "
                           f"that also mention {value}."),
        }

    if kind == "Issue":
        claims = ci[ci["issue"] == value]
        note = f"All claims in the claim index tagged with issue {value!r}."
        entity_note = (f"Highlighted: entities appearing in source records that contain "
                       f"claims tagged {value!r} — records, not actors, are tagged.")
    else:  # Community
        wanted = int(value)
        claims = ci[ci["community"] == wanted]
        note = (f"Claims assigned to Louvain community {wanted} of the claim embedding "
                "space — a grouping of similar claim text, not of people or places.")
        entity_note = (f"Highlighted: entities appearing in source records that contain "
                       f"claims from Louvain community {wanted}.")

    present_keys = {k for k in claims["key"] if k in B["hyper_by_key"]}
    records = {B["hyper_by_key"][k] for k in present_keys}
    entities: set[str] = set()
    for record in records:
        entities |= {n for n in B["bip"].neighbors(record)
                     if B["type_of"].get(n) != "hyperedge"}
    return {
        "entities": entities, "claims": claims,
        "records": int(claims["key"].nunique()), "records_mapped": len(present_keys),
        "focus_id": "",
        "map_note": entity_note,
        "story_note": note,
    }


# ─────────────────────────────────────────────────────────────────────────────
# page
# ─────────────────────────────────────────────────────────────────────────────
public_view = globals().get("PUBLIC_VIEW")
if not public_view:
    st.title("Structure & Story")
    if st.session_state.get("pending_structure_view"):
        st.session_state.story_mode = "Recorded structure and similarity"
    semantic_view = st.radio('Semantic analysis view', ['Nested perspectives', 'Recorded structure and similarity'],
                             horizontal=True, key="story_mode", persist_state="session")
    if semantic_view == 'Nested perspectives':
        from app_pages.nested_semantic_ui import render_nested
        render_nested()
        st.stop()
    st.caption("Explore the recorded network alongside its source claims, then inspect explicit links between Mapping and Listening. "
               "The original graph and semantic-space analysis remain available below.")
    _page_link("app_pages/investment_example.py", "Worked Structure & Story case · care, access and competing interpretations",
               ":material/lightbulb:")

    pending_view = st.session_state.pop("pending_structure_view", None)
    if pending_view:
        st.session_state["structure_views"] = pending_view
    st.session_state.setdefault("structure_views", st.session_state.get("governance_structure_view", "Recorded structure & claims"))
    original_view, linked_view = st.tabs(["Recorded structure & claims", "Mapping–Listening links"],
                                        key="structure_views", on_change="rerun")
    st.session_state["governance_structure_view"] = st.session_state["structure_views"]
with st.container() if public_view else original_view:
    if public_view or original_view.open:
        B = bundle()
        ci = B["ci"]

        controls = st.columns([1, 2])
        with controls[0]:
            kind = st.segmented_control(
                "Focus on", FOCUS_KINDS, default="Zone", key="ss_kind", persist_state="session",
                help="Pick the kind of thing you are deciding about.",
            )
        kind = kind or "Zone"

        with controls[1]:
            if kind == "Zone":
                options = sorted(B["pn"].loc[B["pn"]["node_type"] == "zone", "Label"].tolist())
            elif kind == "Network":
                options = sorted(B["pn"].loc[B["pn"]["node_type"] == "network", "Label"].tolist())
            elif kind == "Issue":
                options = sorted(ci["issue"].dropna().unique().tolist())
            else:
                options = [f"Community {int(c)}" for c in sorted(ci["community"].unique())]
            value = st.selectbox(
                f"{kind}" if kind != "Community" else "Claim community",
                options, key=f"ss_value::{kind}",
                index=(options.index(st.session_state.get("study_zone"))
                       if kind == "Zone" and st.session_state.get("study_zone") in options else 0),
                persist_state="session",
                help=("Each focus is a saved tag or a graph node — nothing is inferred here. "
                      "The claim index carries 2,004 extracted statements with their sources."),
            )
        if kind == "Community":
            value = value.replace("Community ", "")

        F = derive_focus(B, kind, value)
        focus_entities: set[str] = F["entities"]
        focus_claims: pd.DataFrame = F["claims"]

        st.caption(
            f"**How the highlight works** — {F['map_note']} {F['story_note']} "
            "Node size shows structural connectivity, never impact."
        )

        left, right = st.columns([1.05, 1], gap="medium")

        # ── 1. structure ────────────────────────────────────────────────────────────
        with left:
            st.markdown("#### 1 — Where it sits in the recorded network")
            if not focus_entities:
                st.info(
                    f"No graph entities match {value!r} — no source record in this network "
                    "carries it. Absence here means unknown, not proof that nothing exists."
                )
            else:
                deg = B["deg"]
                net = Network(
                    height="540px", width="100%", bgcolor="#ffffff", font_color="#18282d",
                    directed=False, notebook=True, cdn_resources="in_line",
                    select_menu=False, filter_menu=False,
                )
                net.set_options(json.dumps({
                    "nodes": {
                        "borderWidth": 1, "borderWidthSelected": 2,
                        "font": {"size": 12, "face": "SpaceGrotesk, sans-serif"},
                    },
                    "edges": {
                        "smooth": {"type": "continuous"}, "hoverWidth": 1.6,
                    },
                    "physics": {
                        "barnesHut": {
                            "gravitationalConstant": -9500, "centralGravity": 0.28,
                            "springLength": 100, "springConstant": 0.045,
                            "damping": 0.10, "avoidOverlap": 0.12,
                        },
                        "stabilization": {"iterations": 260, "updateInterval": 30},
                    },
                    "interaction": {
                        "hover": True, "tooltipDelay": 120,
                        "hideEdgesOnDrag": True, "navigationButtons": False,
                    },
                }, indent=None))

                for row in B["pn"].itertuples():
                    label = row.Label or row.Id
                    short = (label[:34] + "…") if len(label) > 34 else label
                    in_focus = row.Id in focus_entities
                    net.add_node(
                        row.Id, label=short,
                        title=(f"<b>{redact(label)}</b><br>{row.node_type}"
                               f"<br>links: {deg.get(row.Id, 0)}"
                               f"<br>{'in focus' if in_focus else 'context'}"),
                        color=FOCUS_COLOR if in_focus else CONTEXT_COLOR,
                        size=5.5 + 2.4 * float(np.sqrt(min(deg.get(row.Id, 0), 80))),
                    )
                for row in B["pairs"].itertuples():
                    lit = row.Source in focus_entities and row.Target in focus_entities
                    net.add_edge(
                        row.Source, row.Target,
                        color=FOCUS_EDGE if lit else CONTEXT_EDGE,
                        width=(0.7 + 0.9 * float(np.log1p(int(row.support)))) * (1.35 if lit else 1.0),
                        title=(f"{int(row.support)} shared record(s)"
                               + ("" if lit else "<br>context tie")),
                    )
                st.iframe(offline_graph_html(net), height=560)

                focus_ties = sum(
                    1 for row in B["pairs"].itertuples()
                    if row.Source in focus_entities and row.Target in focus_entities
                )
                m = st.columns(3)
                m[0].metric("Entities highlighted", f"{len(focus_entities):,}",
                            help="Out of the full recorded projection.")
                m[1].metric("Ties among them", f"{focus_ties:,}",
                            help="Derived co-membership ties between highlighted entities.")
                m[2].metric("Graph total",
                            f"{B['n_proj']:,} / {B['n_pairs']:,}",
                            help="entities / derived ties in the full projection.")
                st.caption(
                    f"Full projection: {B['n_proj']:,} entities, {B['n_pairs']:,} derived ties "
                    "(analysis/ecosystem_hypergraph_projection_*.csv). "
                    "**Orange = focus, grey = context.** Ties are shared-record co-membership; "
                    "the seeded spring layout is a display aid — distance means nothing. "
                    "Size = link count, never importance."
                )

        # ── 2. story ────────────────────────────────────────────────────────────────
        with right:
            st.markdown("#### 2 — What the records say")
            if focus_claims.empty:
                st.info(
                    f"No extracted claims are attached to {value!r} in claims_index.csv. "
                    "The claim index covers the platform's PDFs — records without PDF text "
                    "contribute no claims. Unknown, not empty of meaning."
                )
            else:
                others = ci[~ci["claim_id"].isin(set(focus_claims["claim_id"]))]
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=others["x"], y=others["y"], mode="markers", name="other claims",
                    marker=dict(size=5, color="rgba(148, 163, 184, 0.35)",
                                line=dict(width=0, color="white")),
                    hovertemplate="%{customdata}<extra></extra>",
                    customdata=[str(t)[:90] for t in others["source_sentence"]],
                ))
                for polarity, group in focus_claims.groupby(
                        focus_claims["polarity"].fillna("neutral")):
                    color = POLARITY_COLORS.get(str(polarity), "#7d6b4f")
                    fig.add_trace(go.Scatter(
                        x=group["x"], y=group["y"], mode="markers",
                        name=f"{polarity} ({len(group)})",
                        marker=dict(size=9, color=color, line=dict(width=1, color="#ffffff")),
                        hovertemplate="%{customdata}<extra></extra>",
                        customdata=[str(t)[:90] for t in group["source_sentence"]],
                    ))
                fig.update_layout(
                    height=478, template="plotly_white",
                    margin=dict(l=6, r=6, t=6, b=6),
                    xaxis=dict(visible=False), yaxis=dict(visible=False),
                    legend=dict(orientation="h", yanchor="bottom", y=-0.02, x=0,
                                font=dict(size=11)),
                    hoverlabel=dict(bgcolor="white"),
                )
                st.plotly_chart(fig, width="stretch", config={"displaylogo": False})

                m = st.columns(3)
                m[0].metric("Claims in focus", f"{len(focus_claims):,}",
                            help="Out of 2,004 extracted claims.")
                m[1].metric("Source records", f"{focus_claims['source_record_id'].nunique():,}",
                            help="Distinct API records these claims come from.")
                m[2].metric("Documents", f"{focus_claims['source_pdf'].nunique():,}",
                            help="Distinct PDFs behind these claims.")
                st.caption(
                    f"{len(focus_claims):,} of {len(ci):,} claims · "
                    f"{F['records_mapped']} of {F['records']} source records in this focus map "
                    "into the network graph. 2-D UMAP of claim text embeddings "
                    "(embeddings/views/_umap2d.npy): distance = textual similarity, display only. "
                    "**Colours are the extraction's polarity tags on each sentence** "
                    "(positive / neutral / negative) — annotations of what is written, "
                    "not judgements of truth or value."
                )

        # ── 3. quotes ───────────────────────────────────────────────────────────────
        st.markdown("#### 3 — Statements from the records")
        if focus_claims.empty:
            st.info("No statements to show for this focus — see note 2 above.")
        else:
            # Deterministic, issue-diverse sample: one statement per issue, round-robin.
            chosen: list[int] = []
            by_issue = {
                str(issue): list(group.index)
                for issue, group in focus_claims.sort_index().groupby(
                    focus_claims["issue"].fillna("(unmapped)"))
            }
            while len(chosen) < 5 and any(by_issue.values()):
                for issue in sorted(by_issue):
                    if by_issue[issue]:
                        chosen.append(by_issue[issue].pop(0))
                        if len(chosen) >= 5:
                            break
            for i, idx in enumerate(chosen, 1):
                row = focus_claims.loc[idx]
                st.markdown(f"**{i}.** “{redact(str(row['source_sentence']))}”")
                st.caption(
                    f"{redact(str(row['gloss_en']))} · issue: {row['issue']} · "
                    f"{row['claim_type']}/{row['modality']} · {redact(str(row['source_record_name']))} · "
                    f"{row['source_pdf']} p.{row['source_page']} · "
                    f"`{row['source_endpoint']}:{_norm_record(row['source_record_id'])}`"
                )
            st.caption(
                f"Sampled deterministically (one per issue, document order) from "
                f"{len(focus_claims):,} focus claims. Sentences are shown verbatim after name "
                "redaction; they are extracted text, not verified facts."
            )

        # ── 4. reading notes ────────────────────────────────────────────────────────
        with st.expander("4 — How to read this (and how not to)"):
            st.markdown(
                "- **Highlight = co-presence or a tag**, never collaboration, influence, "
                "service delivery, or impact. Two entities lit together share source records; "
                "that is a property of the documentation.\n"
                "- **Node size = structural connectivity, never importance.** The largest nodes "
                "in this graph are where documentation concentrates.\n"
                "- **Claims are extracted sentences** from the platform's PDFs, kept with page "
                "and record provenance. Polarity/issue tags are extraction annotations — not "
                "assessments of truth, performance, or quality.\n"
                "- **Absence is unknown**, not proof of nothing: no tie means no shared record "
                "found; no claim means no PDF text extracted.\n"
                "- **No composite scores are computed here** — no health index, no ranking of "
                "places or partners, no probabilities, no causal or ROI claims. Layout distance "
                "and UMAP distance are display aids only.\n"
                "- Real names found in the source data are redacted on display; the raw files "
                "still hold them (see the Evidence page's open items)."
            )
            c1, c2 = st.columns(2)
            with c1:
                _page_link("app.py", "Open the Evidence page (full record browser)",
                           ":material/query_stats:")
            with c2:
                _page_link("app_pages/ecosystem_brief.py",
                           "Open the Ecosystem overview (map + health)",
                           ":material/travel_explore:")

if not public_view:
    with linked_view:
        if linked_view.open:
            import runpy
            runpy.run_path(str(ROOT / "app_pages" / "structure_lab.py"), init_globals={"EMBEDDED": True})
