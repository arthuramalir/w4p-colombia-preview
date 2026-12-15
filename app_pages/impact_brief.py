"""Study a territory, inspect records and open a scoped worked example."""
import hashlib
import json
import streamlit as st
import perception_analysis as pa
from app_pages.research_data import load_data, entity_records, filter_events
from app_pages.research_ui import listening_record, network_chart
from app_pages.preview_cases import CASES
from app_pages.workspaces import VIEWS, FINANCE, SNAPSHOT, navigate, section_menu, public_analysis, finance_context
from app_pages.territory_workspace import geography, overview, interpretation, portfolio_test

S = st.session_state
BRIEF = "Overview"
EXAMPLES = [
    ("empleo", "Help women enter paid work in Necoclí.", "Care & access", "Compare support packages"),
    ("turismo", "Create paid tourism roles in Necoclí.", "Tourism", "Design a local pilot"),
    ("empleo", "Assess portfolios under delivery and cost uncertainty.", "Portfolio stress test", "Compare eight packages"),
    ("empleo", "Compare grants for employment programmes.", "Bayesian allocation", "Test a synthetic budget"),
]


def scope(data, brief):
    dates = data["events"].event_date.dropna()
    return dict(zone=brief["territory"], issue=brief["issue"],
                period=(dates.min().date(), dates.max().date()), include_undated=True)


def examples(data):
    st.subheader("Worked examples")
    for issue, goal, name, note in EXAMPLES:
        if st.button(f"{name}  ·  {note}  ↗", key="launch_"+name, type="tertiary"):
            apply(data, goal, issue, "All territories" if name in CASES[2:] else "Necoclí", name)


def case_library():
    st.header("Which decision are you exploring?")
    details = [
        ("What would help women enter paid work?", "Necoclí accounts and documents · Test assumptions about care, transport and market access."),
        ("Which tourism pilot could create local jobs?", "Necoclí plan and regional indicators · Compare proposals and define what to monitor."),
        ("Which mix stays affordable when delivery changes?", "Synthetic employment model · Compare eight packages across cost and delivery scenarios."),
        ("How much should a new estimate change funding?", "Synthetic allocation · Vary uncertainty across four options for three groups."),
    ]
    for (_,_,name,_),(question,basis) in zip(EXAMPLES,details):
        st.divider()
        link,description = st.columns([1,2.6],vertical_alignment="center")
        link.button(name+" →",key="library_"+name,on_click=S.__setitem__,args=("pv_case",name))
        description.markdown("**"+question+"**")
        description.caption(basis)


def apply(data, goal, issue, zone, view=BRIEF):
    S.impact_brief = dict(desired_outcome=goal.strip(), issue=issue,
                          theme=pa.ISSUE_LABELS.get(issue, "All themes"), territory=zone)
    S.pending_study_context = scope(data, S.impact_brief)
    S.section_reset = True
    S.edit_brief = False
    S.sample_brief = view in CASES
    S.next_case = view if S.sample_brief else "All examples"
    S.map_layer = "All records"
    S["section_Mapping"] = "Geography"
    S.record_search = ""
    S.next_view = "Worked examples" if S.sample_brief else BRIEF
    st.rerun()


def landing(data, previous):
    zones = sorted({z for values in data["events"].zones for z in values if z.strip()})
    areas = ["All territories", *zones]
    themes = ["All issues", *sorted(pa.ISSUE_ORDER, key=pa.ISSUE_LABELS.get)]
    form, cases = st.columns([1.12,1], gap="large")
    with form:
        st.title("Explore a territory")
        with st.form("impact_start", border=False):
            a,b = st.columns(2)
            theme = b.selectbox("Thematic area", themes,
                format_func=lambda x: pa.ISSUE_LABELS.get(x, "All themes"),
                index=themes.index(previous["issue"]) if previous.get("issue") in themes else None,
                placeholder="Choose a theme", key="brief_theme")
            territory = a.selectbox("Territory", areas,
                index=areas.index(previous["territory"]) if previous.get("territory") in areas else None,
                placeholder="Choose a territory", key="brief_zone")
            goal = st.text_area("Planning question (optional)", value=previous.get("desired_outcome",""),
                key="brief_goal", placeholder="What limits access to paid work in rural areas?", height=88)
            st.caption("Territory and theme filter programme records. Your question travels with your notes and drafts. It does not filter results or set a simulation target.")
            if st.form_submit_button("Explore ecosystem  →", type="primary"):
                if territory:
                    apply(data, goal, theme or "All issues", territory)
                else:
                    st.error("Select a territory or choose All territories.")
        if not previous and "Necoclí" in zones and st.button("Open Necoclí across all themes →", type="tertiary"):
            apply(data,"","All issues","Necoclí")
        if previous:
            st.button("Return without changes", on_click=S.__setitem__, args=("edit_brief",False))
    with cases:
        if previous:
            st.subheader("Current scope")
            st.write(previous["territory"], " / ", previous["theme"])
            st.text(previous["desired_outcome"])
        else:
            examples(data)
            st.caption("Care and tourism use evidence from Necoclí. The two portfolio exercises use synthetic costs and outcomes.")


def mapping(data, events, actors, context):
    st.subheader("Who appears in the records?")
    if actors.empty:
        st.info("No organisations or initiatives are linked to these records.")
    else:
        labels = data["nodes"].set_index("node_id").label.to_dict()
        ids = sorted(actors.node_id.unique(), key=lambda n: labels.get(n,n))
        if S.get("mapped_actor") not in ids:
            S.mapped_actor = ids[0]
        left, right = st.columns([1.25,1])
        with left:
            picked = network_chart(data, events, selected=S.get("mapped_actor"), key="brief_network")
            if picked in ids:
                S.mapped_actor = picked
        with right:
            actor = st.selectbox("Organisation, network or initiative",ids,
                                 format_func=lambda n: labels.get(n,n),key="mapped_actor")
            keys = actors.loc[actors.node_id.eq(actor),"record_key"]
            st.dataframe(events.loc[events.record_key.isin(keys),["label","record_key"]].rename(
                columns={"label":"Source record","record_key":"Reference"}),hide_index=True)
        with st.expander("Actor and initiative directory"):
            directory = data["nodes"].loc[data["nodes"].node_id.isin(ids),["label","node_type","node_id"]].copy()
            directory["Records"] = directory.node_id.map(actors.groupby("node_id").record_key.nunique())
            directory["node_type"] = directory.node_type.replace({"external_entity":"External organisation",
                "w4p_entity":"Programme organisation","prototype":"Initiative","network":"Network"})
            st.dataframe(directory.sort_values("label").rename(columns={"label":"Name","node_type":"Type",
                "node_id":"Reference"}),hide_index=True)
        if st.button("Trace this actor in Sensemaking"):
            S.study_entity = actor
            S.structure_direction = "From Mapping"
            navigate("Sensemaking","Evidence links")
            st.rerun()
        from app_pages.research_data import connection_table
        connections = connection_table(data, context, actor)
        st.subheader("Connections to Listening")
        if connections.empty:
            st.caption("No linked accounts or shared themes in this selection.")
        else:
            st.caption("A shared theme suggests an account to read. It does not establish contact with the organisation.")
            pick = st.selectbox("Inspect account",list(connections.index),
                format_func=lambda i: f"#{connections.loc[i,'record_id']} · {connections.loc[i,'relation']}")
            row = connections.loc[pick]
            st.caption(row.basis)
            listening_record(data["perceptions"].loc[data["perceptions"].record_id.eq(row.record_id)].iloc[0])


def passages(docs):
    st.subheader("Document passages")
    if docs.empty:
        st.caption("No passages match these filters.")
        return
    query = st.text_input("Search English readings, original text or document names")
    if query:
        docs = docs[docs[["gloss_en","source_sentence","source_pdf","claim_id"]].apply(
            lambda series: series.astype(str).str.contains(query,case=False,regex=False)).any(axis=1)]
    if docs.empty:
        st.info("No passages contain this text.")
        return
    st.caption(f"{len(docs):,} passages from {docs.source_pdf.nunique()} documents")
    fields = {"gloss_en":"English reading","source_sentence":"Original passage",
              "source_pdf":"Document","source_page":"Page","claim_id":"Reference"}
    st.dataframe(docs[list(fields)].rename(columns=fields), hide_index=True, height=245)
    st.caption("English readings are provisional. One document can contain several passages.")


def sensemaking(brief, accounts, docs):
    if S.get("structure_question") and S.get("discussion_scope") == brief:
        st.caption("Question from Evidence links")
        st.text(S.structure_question)
    st.subheader("Discussion notes")
    st.write("Compare two explanations against the same records. Record what would help distinguish them.")
    refs = [f"Account #{i}" for i in accounts.record_id] + list(docs.claim_id.astype(str))
    if refs:
        with st.expander("Consult the source records"):
            if not accounts.empty:
                rid = st.selectbox("Read an account", accounts.record_id.tolist(),format_func=lambda i:f"Account #{i}")
                listening_record(accounts[accounts.record_id.eq(rid)].iloc[0])
            passages(docs)
    else:
        st.caption("No matching accounts or passages. You can still record a question for further listening.")
    token = hashlib.sha256(json.dumps(brief,sort_keys=True).encode()).hexdigest()[:16]
    notes = []
    for col, label in zip(st.columns(2), ["A","B"]):
        with col:
            k = token+label
            idea = st.text_area("Explanation "+label, key=k, persist_state="session")
            sources = st.multiselect("Relevant records",refs,key=k+"_refs",persist_state="session")
            notes.append(dict(hypothesis=idea, references=sources))
    question = st.text_input("What would you need to observe or ask next?",key=token+"_ask",persist_state="session")
    st.download_button("Download working notes", json.dumps(dict(brief=brief, hypotheses=notes,
        next_question=question),ensure_ascii=False,indent=2), "working-notes.json","application/json")
    st.caption("These are your interpretations. They do not set numerical effects in the examples.")


def open_sensitivity():
    for src,dst in [("pv_grant","ia_budget"),("pv_view","ia_q"),("pv_sd","ia_sd"),("pv_apply","ia_enabled")]:
        if src in S:
            S[dst] = S[src]
    navigate(FINANCE,"Sensitivity")


def start():
    from pathlib import Path
    st.html(Path(__file__).with_name("portfolio.css"))
    brand,home = st.columns([6,1],vertical_alignment="center")
    brand.html('<div class="w4p">Work4Progress &nbsp; / &nbsp; Colombia</div>')
    previous = S.get("impact_brief", {})
    data = load_data()
    if not previous or S.get("edit_brief"):
        landing(data,previous)
        st.stop()
    if "next_view" in S:
        S.study_view = S.pop("next_view")
    if "next_case" in S:
        S.pv_case = S.pop("next_case")

    if home.button("←  Start",type="tertiary"):
        S.pop("impact_brief")
        st.rerun()
    view = st.segmented_control("Workspace",VIEWS,
        required=True,key="study_view",persist_state="session",label_visibility="collapsed")
    if view == "Engine room":
        from app_pages.research_catalog import engine
        engine()
        st.stop()
    if view == "Worked examples":
        S.setdefault("pv_case", "All examples")
        case = st.segmented_control("Worked example",["All examples",*CASES],required=True,key="pv_case",
            persist_state="session",label_visibility="collapsed")
        if case == "All examples":
            case_library()
            st.stop()
        if S.get("sample_brief"):
            issue,goal,_,_ = EXAMPLES[CASES.index(case)]
            zone = "All territories" if case in CASES[2:] else "Necoclí"
            if previous["desired_outcome"] != goal:
                previous = dict(desired_outcome=goal,issue=issue,theme=pa.ISSUE_LABELS[issue],territory=zone)
                S.impact_brief = previous
                S.pending_study_context = scope(data,previous)
    else:
        if S.pop("section_reset",False):
            S["section_Overview"] = "Activity"
        section = section_menu(view)
    left,right = st.columns([5,1],vertical_alignment="center")
    fixed = view in (FINANCE,"Worked examples") or section in SNAPSHOT
    left.markdown(("Planning context · " if fixed else "")+"**"+previous["territory"]+"**　 /　"+previous["theme"])
    if previous["desired_outcome"]:
        left.text(previous["desired_outcome"])
    right.button("Edit brief", on_click=S.__setitem__, args=("edit_brief",True))
    token = hashlib.sha256(json.dumps(previous,sort_keys=True).encode()).hexdigest()[:16]
    review_key = "review_"+token
    if view in ("Worked examples",FINANCE):
        with st.expander("Evaluation & learning · return to the evidence"):
            st.text_input("What observation would change this decision?",key=review_key,persist_state="session")
            st.button("Investigate in Overview",on_click=navigate,args=(BRIEF,"Activity"))
        if view == FINANCE:
            finance_context(section)
            public_analysis(section)
            st.stop()
        if case == "Bayesian allocation":
            st.button("Inspect this calculation in Finance & Portfolio",type="tertiary",
                      on_click=open_sensitivity)
        elif case == "Portfolio stress test":
            st.button("Open the same scenarios in Finance & Portfolio",type="tertiary",
                      on_click=navigate,args=(FINANCE,"Scenarios"))
        else:
            st.button("Explore the territory’s perspectives",type="tertiary",
                      on_click=navigate,args=("Sensemaking","Perspectives"))
        if not S.get("sample_brief"):
            st.caption("The example uses its own evidence and assumptions. Your brief is included as context in the draft.")
        if case == "Portfolio stress test":
            portfolio_test()
            st.stop()
        return case
    if S.get(review_key):
        st.markdown("**Review question**")
        st.text(S[review_key])
    if section in SNAPSHOT:
        st.caption("Fixed coverage · "+SNAPSHOT[section]+". This analysis uses its own source coverage and controls.")
        public_analysis(section)
        st.stop()
    context = scope(data,previous)
    with st.expander("Filter records by date"):
        dates, include = st.columns([2,1])
        period = dates.date_input("Event date or reporting quarter",context["period"],
            key="public_period",persist_state="session")
        if len(period) != 2:
            st.info("Choose the end date to complete the range.")
            st.stop()
        context.update(period=period,include_undated=include.checkbox("Include undated records",
            value=True,key="public_undated",persist_state="session"))
    if context != scope(data,previous):
        st.caption(f"{period[0]} to {period[1]} · " + ("Includes undated records" if context["include_undated"] else "Dated records only"))
    for name,value in context.items():
        S["study_"+("undated" if name=="include_undated" else name)] = value
    S.pending_study_context = dict(context)
    events = filter_events(data["events"], context)
    keys = set(events.record_key)
    actors = entity_records(data,keys)
    docs = data["claims"][data["claims"].record_key.isin(keys)]
    if previous["issue"] != "All issues":
        docs = docs[docs.issue.eq(previous["issue"])]
    accounts = data["perceptions"][data["perceptions"].record_key.isin(keys)]
    note_scope = dict(previous,period=[str(d) for d in period],include_undated=context["include_undated"])
    if section == "Evidence links":
        S.current_evidence_scope = note_scope
    if section == "Perspectives":
        interpretation(accounts,docs)
        st.button("Compare hypotheses",on_click=navigate,args=("Sensemaking","Hypotheses"))
    elif section == "Hypotheses":
        sensemaking(note_scope,accounts,docs)
    elif events.empty:
        st.info("No records match these filters. Broaden the dates or edit the brief.")
    elif section == "Activity":
        overview(data,events,actors,accounts,docs)
    elif section == "Geography":
        geography(events)
    elif section == "Actors":
        mapping(data,events,actors,context)
    elif section == "Documents":
        passages(docs)
    elif section == "Source records":
        query = st.text_input("Find a record by name or reference",key="record_search")
        match = events.label.str.contains(query,case=False,regex=False) | events.record_key.str.contains(query,case=False,regex=False)
        exact = events[events.record_key.eq(query)]
        if len(exact):
            row = exact.iloc[0]
            st.subheader(row.label)
            st.caption(f"{row.source_type} · {row.record_key} · {row.date_basis}")
            st.write("Territories · "+(", ".join(row.zones) or "Unassigned"))
            st.write("Themes · "+(", ".join(pa.ISSUE_LABELS.get(i,i) for i in row.issues) or "No theme recorded"))
            linked = actors[actors.record_key.eq(query)].node_id
            names = data["nodes"].loc[data["nodes"].node_id.isin(linked),"label"]
            if len(names):
                st.write("Linked organisations and initiatives · "+", ".join(names))
            if row.source_endpoint == "perceptions":
                for _,account in accounts[accounts.record_key.eq(query)].iterrows():
                    listening_record(account)
            st.button("Show all records",on_click=S.__setitem__,args=("record_search",""))
        st.dataframe(events.loc[match,["source_type","label","event_date","record_key"]].sort_values(
            "event_date",ascending=False).rename(columns={"source_type":"Source","label":"Record",
            "event_date":"Date or reporting quarter","record_key":"Reference"}),hide_index=True)
    else:
        public_analysis(section)
    st.stop()
