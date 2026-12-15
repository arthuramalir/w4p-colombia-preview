"""Small shared displays for the mapping/listening workspace."""
import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import perception_analysis as pa


def network_chart(data, records, *, selected=None, key="research_graph", limit=60):
    from app_pages.research_data import actor_links, entity_records
    keys = set(records.record_key)
    inc = entity_records(data, keys)
    links = actor_links(data, keys)
    graph = nx.Graph()
    graph.add_nodes_from(inc.node_id.unique())
    graph.add_edges_from(links[["source", "target"]].itertuples(index=False, name=None))
    if not graph:
        st.info("No mapped actors or initiatives are connected to these source records.")
        return None
    keep = sorted(graph, key=lambda n: (-graph.degree(n), n))[:limit]
    if selected in graph and selected not in keep:
        keep = [selected] + keep[:limit - 1]
    if selected in graph and key == "brief_network":
        if st.toggle("Only immediate connections", key="brief_neighbours"):
            keep = [selected] + sorted(graph.neighbors(selected), key=lambda n:(-graph.degree(n), n))[:limit-1]
    shown = graph.subgraph(keep)
    positions = nx.spring_layout(shown, seed=42)
    labels = data["nodes"].set_index("node_id").label.to_dict()
    x, y = [], []
    for a, b in shown.edges:
        x.extend([positions[a][0], positions[b][0], None])
        y.extend([positions[a][1], positions[b][1], None])
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", hoverinfo="skip",
                              line={"color": "#d3d2ca", "width": 1}, showlegend=False))
    ids = list(shown)
    kinds = data["nodes"].set_index("node_id").node_type.to_dict()
    colours = {"prototype":"#377eb8","network":"#926e9c"}
    def colour(n):
        return "#e56a80" if n == selected else colours.get(kinds.get(n),"#527681")
    fig.add_trace(go.Scatter(
        x=[positions[n][0] for n in ids], y=[positions[n][1] for n in ids],
        mode="markers", customdata=ids, text=[labels.get(n, n) for n in ids],
        hovertemplate="%{text}<extra></extra>", showlegend=False,
        marker={"size": [11 + min(graph.degree(n), 20) * .5 for n in ids],
                "color": [colour(n) for n in ids]},
    ))
    fig.update_layout(height=340, margin=dict(l=0, r=0, t=0, b=0),
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    event = st.plotly_chart(fig, width="stretch", key=key, on_select="rerun",
                           selection_mode="points", config={"displayModeBar": False})
    st.html('<div style="font-size:0.94rem">' + "　".join(
        f'<span style="color:{color}">●</span> {label}' for color,label in [
            ("#e56a80","Selected"),("#377eb8","Initiative"),("#926e9c","Network"),("#527681","Organisation")]) + '</div>')
    st.caption(f"{len(shown)} of {len(graph)} shown. Lines connect entries in the same record. Larger dots have more connections. Distance has no geographic meaning.")
    points = event.selection.points
    picked = points[-1].get("customdata") if points else None
    previous = st.session_state.get(f"{key}_consumed")
    st.session_state[f"{key}_consumed"] = picked
    return picked if picked != previous else None


def _save_pick(widget_key, study_key):
    st.session_state[study_key] = st.session_state[widget_key]


def study_picker(label, options, *, key, study_key, format_func=None):
    """Page widgets mirror durable, non-widget study state in both directions."""
    current = st.session_state.get(study_key)
    wanted = current if current in options else options[0]
    if st.session_state.get(key) != wanted:
        st.session_state[key] = wanted
    value = st.selectbox(label, options, key=key, format_func=format_func,
                         on_change=_save_pick, args=(key, study_key))
    st.session_state[study_key] = value
    return value


def listening_record(row, *, prefix="listening"):
    st.markdown(f"**Listening record #{row.record_id}**")
    date = "Undated" if pd.isna(row.event_date) else str(row.event_date.date())
    st.caption(f"{date} · {row.zone} · {row.gender} · {row.age} · {row.occupation}")
    a, b = st.columns(2)
    with a:
        st.markdown("**Recorded challenges**")
        st.write(row.retos_clean or "No challenge text recorded.")
    with b:
        st.markdown("**Recorded opportunities**")
        st.write(row.oportunidades_clean or "No opportunity text recorded.")
    st.caption("Source: raw/perceptions.json · " + row.record_key +
               ". Recorded text with standard facilitator prompts removed and known names redacted; "
               "not necessarily a verbatim transcript.")
