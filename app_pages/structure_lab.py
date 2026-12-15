"""Structure & Story: explicit mapping/listening paths and candidate links."""
import streamlit as st
from app_pages.research_data import load_data, filter_events, entity_records, listening_view, connection_table
from app_pages.research_ui import network_chart, listening_record, study_picker
from app_pages.study_context import context, scope_caption

if globals().get("EMBEDDED", False):
    st.subheader("Mapping–Listening links")
else:
    st.title("Structure & Story · Mapping × Listening")
st.write("Select a mapped actor or a listening account. Inspect the relationship and its evidence "
         "before carrying a research question into an experiment.")
scope_caption()
data, ctx = load_data(), context()
events = filter_events(data["events"], ctx)
members = entity_records(data, set(events.record_key))
labels = data["nodes"].set_index("node_id").label.to_dict()
people = listening_view(data, ctx)
st.session_state.setdefault("structure_direction", "From Mapping")
direction = st.segmented_control("Start from", ["From Mapping", "From Listening"],
                                 key="structure_direction", persist_state="session") or "From Mapping"
entity = st.session_state.study_entity
record = st.session_state.study_record
if direction == "From Mapping":
    options = members.node_id.value_counts().index.tolist()
    if not options:
        st.info("No mapped actor or initiative is connected to this study scope.")
        st.stop()
    entity = study_picker("Mapped actor or initiative", options, format_func=lambda n: labels.get(n, n),
                          key="structure_actor_picker", study_key="study_entity")
    st.session_state.study_entity = entity
    connections = connection_table(data, ctx, entity)
else:
    if people.empty:
        st.info("No individual listening records are available in this scope. Mapping context remains available in Mapping.")
        st.stop()
    options = people.record_id.tolist()
    record = study_picker("Listening account", options, format_func=lambda r: f"Listening record #{r}",
                          key="structure_record_picker", study_key="study_record")
    st.session_state.study_record = record
    candidates = []
    for eid in members.node_id.unique():
        table = connection_table(data, ctx, eid)
        hit = table[table.record_id.eq(record)]
        if not hit.empty:
            candidates.append((eid, hit.iloc[0]))
    if not candidates:
        listening_record(people[people.record_id.eq(record)].iloc[0])
        st.info("No recorded actor association or shared-territory thematic candidate was found. "
                "This account does not establish a participant–initiative relationship.")
        st.stop()
    options = [eid for eid, _ in candidates]
    entity = study_picker("Mapped connection to inspect", options, format_func=lambda n: labels.get(n, n),
                          key="structure_candidate_picker", study_key="study_entity")
    st.session_state.study_entity = entity
    connections = connection_table(data, ctx, entity)
    connections = connections[connections.record_id.eq(record)]

direct = connections[connections.relation.eq("Same listening record")]
proposed = connections[~connections.relation.eq("Same listening record")]
left, right = st.columns([1, 1.2])
with left:
    st.subheader("Mapping · structural context")
    actor_keys = set(members.loc[members.node_id.eq(entity), "record_key"])
    neighborhood = events[events.record_key.isin(actor_keys)]
    clicked = network_chart(data, neighborhood, selected=entity, key="structure_network", limit=40)
    if clicked and clicked != entity:
        st.session_state.study_entity = clicked
        st.rerun()
    st.caption(f"{len(neighborhood)} source records associated with {labels.get(entity, entity)} in this scope.")
    with st.expander("Inspect the mapped source records"):
        st.dataframe(neighborhood[["label", "event_date", "date_basis", "record_key"]], hide_index=True)
with right:
    st.subheader("Listening · connected accounts")
    st.caption(f"{len(direct)} recorded associations · {len(proposed)} unreviewed thematic candidates")
    if connections.empty:
        st.info("No connected listening account was found. There is no basis here to infer opinions about this actor.")
    else:
        relation_mode = st.segmented_control("Connection evidence", ["All connections", "Recorded associations only"],
                                             default="Recorded associations only", key="structure_relation_mode")
        visible = direct if relation_mode == "Recorded associations only" else connections
        if visible.empty:
            st.info("No recorded association. Choose All connections to inspect thematic candidates; "
                    "they do not establish actual participation, exposure, or an opinion about this actor.")
        else:
            options = visible.record_id.tolist()
            record = study_picker("Connected listening record", options, format_func=lambda r: f"Listening record #{r}",
                                  key="structure_connected_record", study_key="study_record")
            st.session_state.study_record = record
            link = visible[visible.record_id.eq(record)].iloc[0]
            st.markdown(f"**{link.relation}**")
            st.write(link.basis)
            st.caption(link.status)
            listening_record(people[people.record_id.eq(record)].iloc[0])

st.subheader("Evidence paths between Mapping and Listening")
if not connections.empty:
    st.dataframe(connections[["record_id", "relation", "basis", "status"]], hide_index=True, width="stretch")
st.caption("Same listening record = an actor appears in that record's incidence data. "
           "Thematic candidate = overlap between actor-associated document topics and a listening record's lexical mentions "
           "within a shared territory. Neither establishes influence or a causal effect. "
           "Documentary source geography is contextual, not a claim-level location.")
question = st.text_input("Research question to explore", placeholder="How could changing this initiative affect participation and perceived fairness?",
                         key="structure_question", persist_state="session")
if st.button("Discuss this relationship" if globals().get("PUBLIC_VIEW") else "Use this focus in a decision experiment", type="primary", icon=":material/science:", key="structure_use_focus"):
    eligible = set(connections.record_id)
    st.session_state.experiment_focus = {
        "context": ctx, "entity_id": entity, "entity_label": labels.get(entity, entity),
        "record_id": record if record in eligible else None,
        "connection_basis": (connections.loc[connections.record_id.eq(record), "relation"].iloc[0]
                             if record in eligible else "No listening link selected"),
        "question": question, "evidence_records": sorted(set(members.loc[members.node_id.eq(entity), "record_key"])),
    }
    if globals().get("PUBLIC_VIEW"):
        from app_pages.workspaces import navigate
        st.session_state.discussion_scope = st.session_state.current_evidence_scope
        navigate("Sensemaking", "Hypotheses")
        st.rerun()
    st.switch_page("app_pages/experiments.py")
