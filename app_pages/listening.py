"""Listening: recorded accounts first, coverage methods second."""
import pandas as pd
import streamlit as st
import perception_analysis as pa
from app_pages.research_data import load_data, listening_view
from app_pages.research_ui import listening_record, study_picker
from app_pages.study_context import context, scope_caption

if globals().get("PUBLIC_VIEW"):
    from app_pages.workspaces import navigate
    def show_sessions():
        st.session_state.map_layer = "Listening sessions"
        navigate("Mapping","Geography")
    title,link = st.columns([2,1])
    title.subheader("Listening accounts")
    link.button("Map listening sessions →",type="tertiary",on_click=show_sessions)
    st.caption("The map uses territory, theme and date. The filters below apply to accounts only.")
else:
    st.title("Listening · recorded perspectives")
    scope_caption()
data, ctx = load_data(), context()
view = listening_view(data, ctx)
search = st.text_input("Search the original Spanish accounts",key="listening_search",placeholder="Try precios, transporte or cuidado")
if search:
    view = view[view.text_clean.str.contains(search, case=False, regex=False, na=False)]
with st.expander("Filter by gender, age or occupation") :

    columns = st.columns(3)
    for col, field, label in zip(columns, ["gender", "age", "occupation"], ["Gender", "Age band", "Occupation"]):
        with col:
            chosen = st.multiselect(label, sorted(view[field].unique()), key=f"listening_{field}")
            if chosen:
                view = view[view[field].isin(chosen)]
if not globals().get("PUBLIC_VIEW"):
    m1, m2, m3 = st.columns(3)
    m1.metric("Listening records in view", len(view))
    m2.metric("With a source event date", int(view.event_date.notna().sum()))
    m3.metric("Territories represented", view.zone.nunique())
st.caption(f"{len(view)} accounts in view · Participants were selected purposefully. Topic counts cannot estimate how common an opinion is in Necoclí.")
if view.empty:
    st.info("No listening records match. This is a gap in the selected evidence, not evidence of silence or agreement.")
else:
    hits = data["hits"][data["hits"].record_id.isin(view.record_id)]
    left, right = st.columns([1, 1.3])
    with left:
        st.subheader("What issues occur in the accounts?")
        counts = hits.groupby("issue_label").record_id.nunique().sort_values(ascending=False)
        if len(counts):
            st.bar_chart(counts.rename("Records mentioning issue"), horizontal=True)
        st.caption("Lexical mention screen after facilitator-prompt removal. One record may mention several issues. "
                   "These are topics, not reviewed narrative profiles or opinion scores.")
    with right:
        st.subheader("Read the accounts")
        options = view.record_id.tolist()
        themes = hits.groupby("record_id").issue_label.agg(lambda series: ", ".join(sorted(set(series)))).to_dict()
        labels = {r.record_id:f"#{r.record_id} · {r.occupation} · {themes.get(r.record_id,'No tagged themes')}" for r in view.itertuples()}
        picked = study_picker("Listening record", options, format_func=labels.get,
                              key="listening_record_picker", study_key="study_record")
        row = view[view.record_id.eq(picked)].iloc[0]
        st.session_state.study_record = picked
        listening_record(row)
        if globals().get("PUBLIC_VIEW"):
            from app_pages.territory_workspace import readings, fingerprint_runs, ROOT
            path = ROOT / "semantic_pipeline/data/perspective_readings.json"
            if path.exists() and (ROOT/"analysis/semantic_evaluation/passages.jsonl").exists():
                sample,_ = readings((fingerprint_runs(),path.stat().st_mtime_ns))
                summaries = [r["summary_en"] for p,r,_ in sample if p["source_record_key"] == row.record_key]
                if summaries:
                    with st.expander("Provisional English readings"):
                        for summary in summaries:
                            st.write(pa.redact(summary))
        if st.button("Connect this account to Mapping", icon=":material/account_tree:", key="listening_connect_account"):
            st.session_state.study_record = picked
            st.session_state["structure_direction"] = "From Listening"
            if globals().get("PUBLIC_VIEW"):
                from app_pages.workspaces import navigate
                navigate("Sensemaking", "Evidence links")
                st.session_state["structure_direction"] = "From Listening"
                st.rerun()
            st.session_state["pending_structure_view"] = "Mapping–Listening links"
            st.switch_page("app_pages/structure_story.py")
    st.subheader("When were these accounts recorded?")
    dated = view.dropna(subset=["event_date"])
    if not dated.empty:
        months = dated.event_date.dt.to_period("M").value_counts().sort_index()
        months.index = months.index.to_timestamp()
        st.bar_chart(months.rename("Listening records"))
    st.caption("Source listening dates. Different dates may represent different people; this is not a panel of opinion change. "
               f"{view.event_date.isna().sum()} selected records are undated.")
    with st.expander("Browse and export the selected listening evidence"):
        export = view[["record_id", "event_date", "zone", "gender", "age", "occupation", "retos_clean", "oportunidades_clean"]]
        st.dataframe(export, hide_index=True, width="stretch")
        st.download_button("Download redacted listening records", export.to_csv(index=False).encode(),
                           "listening_scope.csv", "text/csv")
with st.expander("Coverage, coding and population reference frames"):
    st.write("The screen uses recorded accounts and keyword matches. Positions and narrative interpretations need "
             "separate coding and review. Unexpressed opinions remain unknown.")
    if globals().get("EMBEDDED", False):
        st.caption("Use Against the semantic map and Against government data above for the original Listening analyses.")
    else:
        st.page_link("app_pages/perceptions.py", label="Listening coverage: semantic taxonomy, SISBEN and DANE references")
