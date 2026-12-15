"""Mapping: dated ecosystem records and documented actor relationships."""
import pandas as pd
import streamlit as st
from app_pages.research_data import load_data, filter_events, entity_records, actor_links
from app_pages.research_ui import network_chart, study_picker
from app_pages.study_context import context, scope_caption

if globals().get("EMBEDDED", False):
    st.subheader("Time & activity · scoped mapping")
else:
    st.title("Mapping · ecosystem study")
st.write("Study mapped actors, initiatives and recorded activities over time. "
         "Carry the same territory, period and issue into Listening and Structure & Story.")
scope_caption()
data, ctx = load_data(), context()
events = filter_events(data["events"], ctx)
actors = entity_records(data, set(events.record_key))
m1, m2, m3, m4 = st.columns(4)
m1.metric("Source records in scope", len(events))
m2.metric("Actors & initiatives", actors.node_id.nunique())
m3.metric("Dated records", int(events.event_date.notna().sum()))
m4.metric("Undated records", int(events.event_date.isna().sum()))
st.caption("Counts describe this export's documentation. A change in recording volume is not a change in population activity.")
if events.empty:
    st.info("No source records match this scope. Change the territory, event period, issue, or undated-record setting.")
else:
    st.subheader("What was recorded over time?")
    dated = events.dropna(subset=["event_date"]).copy()
    if not dated.empty:
        dated["month"] = dated.event_date.dt.to_period("M").dt.to_timestamp()
        timeline = dated.groupby(["month", "source_type"]).size().unstack(fill_value=0)
        timeline = timeline.reindex(pd.date_range(timeline.index.min(), timeline.index.max(), freq="MS"), fill_value=0)
        st.line_chart(timeline, x_label="Source event month", y_label="Source records")
        lo, hi = ctx["period"]
        span = pd.Timestamp(hi) - pd.Timestamp(lo) + pd.Timedelta(days=1)
        previous_ctx = dict(ctx, period=((pd.Timestamp(lo) - span).date(),
                                         (pd.Timestamp(lo) - pd.Timedelta(days=1)).date()), include_undated=False)
        previous = filter_events(data["events"], previous_ctx)
        st.caption(f"Dated records: {len(dated)} in selected period; {len(previous)} in the preceding "
                   f"equal-length period. Source dates and reporting quarters are included; missing dates never become zero activity.")
    else:
        st.info("Only undated records match. A temporal comparison cannot be computed for them.")
    st.subheader("Who appears in these records?")
    picked = network_chart(data, events, selected=st.session_state.study_entity, key="mapping_network")
    if picked:
        st.session_state.study_entity = picked
    options = sorted(set(actors.node_id))
    labels = data["nodes"].set_index("node_id").label.to_dict()
    if options:
        current = st.session_state.study_entity
        selected = study_picker("Actor or initiative to investigate", options,
                                 format_func=lambda n: labels.get(n, n), key="mapping_entity_picker",
                                 study_key="study_entity")
        if st.button("Investigate in Structure & Story", icon=":material/account_tree:"):
            st.session_state.study_entity = selected
            if globals().get("PUBLIC_VIEW"):
                from app_pages.workspaces import navigate
                navigate("Sensemaking", "Evidence links")
                st.session_state["structure_direction"] = "From Mapping"
                st.rerun()
            st.session_state["pending_structure_view"] = "Mapping–Listening links"
            st.session_state["structure_direction"] = "From Mapping"
            st.switch_page("app_pages/structure_story.py")
    st.subheader("Source activity register")
    shown = events.sort_values("event_date", ascending=False, na_position="last").copy()
    shown["Territories"] = shown.zones.map(lambda z: "; ".join(z) or "Unassigned")
    st.dataframe(shown[["event_date", "date_basis", "label", "source_type", "Territories", "record_key"]],
                 hide_index=True, width="stretch")
    st.caption("This is an event/documentation register, not a reconstructed history of active organizations. "
               "A source record's territory is contextual; it does not locate every statement in its attachments.")
    st.download_button("Download scoped mapping records", shown.drop(columns=["zones", "networks", "topics", "issues"]).to_csv(index=False).encode(),
                       "mapping_scope.csv", "text/csv")
with st.expander("Mapping methods and diagnostics"):
    if globals().get("EMBEDDED", False):
        st.caption("The original Zones, Readiness & health, governance, prototype, evaluation, listening, co-creation "
                   "and full-map analyses remain in the Mapping tabs above.")
    else:
        st.page_link("app_pages/ecosystem_brief.py", label="Recorded-network diagnostics and stage views")
    st.page_link("app_pages/thematic_map.py", label="Document themes by source-record territory")
