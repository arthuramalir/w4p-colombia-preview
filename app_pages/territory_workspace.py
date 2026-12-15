"""Source-linked exploration, interpretation and portfolio comparisons."""
from hashlib import sha256
import json

import pandas as pd
import plotly.express as px
import streamlit as st
from app_pages.basemaps import basemap

import perception_analysis as pa
from app_pages.research_data import ROOT
from app_pages.workspaces import navigate
from semantic_pipeline.automatic_results import fingerprint_runs, flatten, load_run

S = st.session_state


def coverage_map(events, compact=False):
    """Only display exported zone points. The table also includes unlocated records."""
    records = events.explode("zones").copy()
    records["zones"] = records.zones.fillna("").str.strip().replace("", "Unassigned")
    focus = S.get("study_zone","All territories")
    if compact and focus != "All territories":
        records = records[records.zones.eq(focus)]
    counts = records.groupby("zones").record_key.nunique().sort_values(ascending=False)
    points = []
    path = ROOT / "processed/zones.csv"
    if path.exists():
        for zone in pd.read_csv(path).itertuples():
            if zone.name not in counts:
                continue
            try:
                loc = json.loads(zone.location_json)
                lat, lon = float(loc["lat"]), float(loc["long"])
            except (TypeError, ValueError, KeyError):
                continue
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                points.append(dict(Territory=zone.name, Records=int(counts[zone.name]), lat=lat, lon=lon))
    if points:
        frame = pd.DataFrame(points)
        fig = px.scatter_map(frame, lat="lat", lon="lon", hover_name="Territory",
            hover_data={"lat":False,"lon":False,"Records":True}, size="Records", size_max=34,
            color_discrete_sequence=["#bc327f"], map_style=basemap("coverage"),
            zoom=10 if len(points)==1 else (4.7 if compact else 5.35),
            center=dict(lat=(frame.lat.max()+frame.lat.min())/2,lon=(frame.lon.max()+frame.lon.min())/2))
        fig.update_traces(marker=dict(sizemin=7,opacity=.85))
        fig.update_layout(height=285 if compact else 425,margin=dict(t=0,b=0,l=0,r=0))
        st.plotly_chart(fig, key="zone_map_"+str(compact), config={"scrollZoom":False},
                        alt="Programme records by territory. "+", ".join(f"{k} {v}" for k,v in counts.items()))
    else:
        st.info("No programme coordinates for these records.")
    st.caption("Marker size shows record count at each territory’s reference point. Individual locations are unavailable.")
    st.caption(" · ".join(f"{k} {v:,}" for k,v in counts.items()))
    if not compact and focus != "All territories" and len(counts)>1:
        st.caption(f"Every record here includes {focus}. Other points show territories tagged on those same records.")
    return records, counts


def open_record(key):
    S.record_search = key
    navigate("Overview","Source records")


def geography(events):
    st.subheader("Where is the programme documented?")
    layers = {"All records":None,"Listening sessions":"session-listenings","Accounts":"perceptions",
              "Initiatives":"protots","Co-creation":"session-cocreations"}
    layer = st.radio("Map layer",list(layers),horizontal=True,key="map_layer",label_visibility="collapsed")
    selected = events if layers[layer] is None else events[events.source_endpoint.eq(layers[layer])]
    if selected.empty:
        st.info("No records for this layer in the current selection. Try All records or edit the brief.")
        return
    a,b = st.columns([1.45,1],gap="large")
    with a:
        records,counts = coverage_map(selected)
    with b:
        zone = st.selectbox("Browse records by territory",counts.index)
        rows = records[records.zones.eq(zone)].sort_values("event_date",ascending=False)
        st.caption("A record can cover several territories. Counts describe documentation, not local need.")
        labels = {r.record_key:f"{r.label} · {r.record_key}" for r in rows.itertuples()}
        key = st.selectbox("Open a record",rows.record_key,format_func=labels.get)
        st.button("View source details",on_click=open_record,args=(key,))
        st.dataframe(rows[["label","source_type"]].rename(columns={"label":"Record","source_type":"Type"}),
                     hide_index=True,height=245)


def overview(data, events, actors, accounts, docs):
    dated = events.dropna(subset=["event_date"]).sort_values("event_date",ascending=False)
    types = events.source_endpoint
    for col, (label,value) in zip(st.columns(4), [
        ("Organisations & networks", actors.loc[actors.node_type.ne("prototype"),"node_id"].nunique()),
        ("Initiatives", actors.loc[actors.node_type.eq("prototype"),"node_id"].nunique()),
        ("Listening sessions", types.eq("session-listenings").sum()),
        ("Individual accounts", len(accounts))]):
        col.metric(label,value)
    left,right = st.columns([1.2,1],gap="large")
    with right:
        st.subheader("Programme coverage")
        coverage_map(events,compact=True)
        st.button("Explore map layers →",type="tertiary",on_click=navigate,args=("Mapping","Geography"))
    with left:
        st.subheader("Recorded activity")
        if not dated.empty:
            chart = dated.assign(Quarter=dated.event_date.dt.to_period("Q").astype(str),
                Activity=dated.source_endpoint.map({"session-listenings":"Listening sessions",
                "perceptions":"Accounts","session-cocreations":"Co-creation","protots":"Initiatives"}).fillna("Other records"))
            freq = chart.groupby(["Quarter","Activity"]).size().reset_index(name="Records")
            fig = px.bar(freq,x="Quarter",y="Records",color="Activity",color_discrete_map={
                "Accounts":"#73bbae","Listening sessions":"#bc327f","Co-creation":"#4181bb",
                "Initiatives":"#527681","Other records":"#d0d6d9"})
            quarters = pd.period_range(dated.event_date.min(), dated.event_date.max(), freq="Q")
            fig.update_xaxes(tickangle=-35, type="category",categoryorder="array",categoryarray=quarters.astype(str).tolist())
            fig.update_layout(height=295,margin=dict(t=0,l=0,r=0,b=0),xaxis_title=None,
                              legend=dict(orientation="h",title=None,y=-.22))
            st.plotly_chart(fig,config={"displayModeBar":False},alt="Records by quarter and type")
        latest_period = str(dated.event_date.max().to_period("Q")) if len(dated) else "none"
        st.caption(f"Latest recorded quarter · {latest_period}. Chart includes {len(dated)} dated records and excludes {len(events)-len(dated)} undated records. Activity reflects documentation.")
    st.divider()
    latest, themes = st.columns([1,1.2],gap="large")
    with latest:
        st.subheader("Latest records")
        if dated.empty:
            st.caption("No dated records in this selection.")
        for row in dated.head(4).itertuples():
            date = (str(row.event_date.to_period("Q")) if row.date_basis=="reporting quarter"
                    else row.event_date.strftime("%d %b %Y"))
            st.caption(f"{date}  ·  {row.record_key}")
            st.button(row.label,key="recent_"+row.record_key,type="tertiary",on_click=open_record,args=(row.record_key,))
    with themes:
        st.subheader("Themes in Listening and documents")
        hits = data["hits"][data["hits"].record_id.isin(accounts.record_id)]
        counts = pd.concat([hits.groupby("issue").record_id.nunique().rename("Accounts"),
                            docs.groupby("issue").claim_id.nunique().rename("Claims")],axis=1).fillna(0).astype(int)
        counts = counts.loc[counts.index.isin(pa.ISSUE_ORDER)]
        counts.index = counts.index.map(pa.ISSUE_LABELS)
        counts.index.name = "Theme"
        if not counts.empty:
            st.dataframe(counts.sort_values(["Accounts","Claims"],ascending=False),
                column_config={k:st.column_config.ProgressColumn(k,min_value=0,
                max_value=max(1,int(counts[k].max())),format="%d") for k in counts},height=285)
        st.caption("Accounts may mention multiple themes. Counts use matched terms in the selected accounts and issue labels on document claims. Each column has its own scale.")
    with themes:
        if not accounts.empty and set(accounts.zone)=={"Necoclí"}:
            ref = pa.load_population_reference()
            if ref:
                st.write(f"Women account for {accounts.gender.eq('Women').mean():.0%} of these Listening records and {ref['women_share']:.0%} of the projected municipal population.")
                st.caption(f"DANE {ref['year']} · All ages. Listening participants were selected purposefully. These samples describe different groups.")


@st.cache_data(show_spinner=False,max_entries=3)
def readings(snapshot):
    sample = ROOT / "analysis/semantic_evaluation/passages.jsonl"
    mappings = ROOT / "semantic_pipeline/data/perspective_readings.json"
    passages = [json.loads(line) for line in sample.read_text(encoding="utf8").splitlines() if line.strip()]
    annotations = {r["passage_id"]:r for r in json.loads(mappings.read_text(encoding="utf8"))["readings"]}
    run = load_run()
    auto = flatten({"llm":run["results"]["llm"]},passages)
    extracted = auto.groupby("passage_id").reading_en.agg(list).to_dict()
    rows = []
    for p in passages:
        rid = p["passage_id"]
        annotation = annotations.get(rid)
        if not annotation or sha256(p["text_es"].encode()).hexdigest() != annotation["source_text_sha256"]:
            continue
        rows.append((p,annotation,extracted.get(rid,[])))
    return rows,run["run_id"]


def interpretation(accounts,docs):
    st.header("What are people reporting?")
    path = ROOT / "semantic_pipeline/data/perspective_readings.json"
    if not path.exists() or not (ROOT/"analysis/semantic_evaluation/passages.jsonl").exists():
        st.info("The English interpretation sample is unavailable. Review the source records below.")
        return
    rows,run = readings((fingerprint_runs(),path.stat().st_mtime_ns))
    ids,keys = set(docs.claim_id),set(accounts.record_key)
    groups = {}
    sources = set()
    matched = 0
    for p,r,auto in rows:
        account = p["source_kind"]=="listening_account"
        if not (p["source_record_key"] in keys if account else ids.intersection(p.get("legacy_claim_ids",[]))):
            continue
        sources.add(p["source_record_key"] if account else p["document_id"])
        groups.setdefault(r["perspective_family_en"],[]).append((p,r,auto))
        matched += bool(auto)
    n = sum(map(len,groups.values()))
    st.caption(f"{n} of {len(rows)} sample passages match this scope · {len(sources)} distinct accounts or documents · {matched} passages with saved model extractions.")
    if not groups:
        st.info("No source-matched interpretations in the sample for this selection. Broaden the scope or use the records below.")
        return
    st.write("These provisional English readings group related passages. Repeated statements can come from one source.")
    st.caption(f"Underlying selection · {len(accounts)} accounts and {docs.claim_id.nunique():,} document claims. Only the matched sample above has been interpreted here.")
    choices = sorted(groups,key=lambda k:-len(groups[k]))
    with st.expander("Which interpretations draw on several sources?", expanded=True):
        counts = []
        for label in choices:
            refs = {p["source_record_key"] for p,_,_ in groups[label] if p["source_kind"]=="listening_account"}
            pdfs = {p["document_id"] for p,_,_ in groups[label] if p["source_kind"]!="listening_account"}
            counts.append({"Working interpretation":label,"Accounts":len(refs),"Documents":len(pdfs),"Passages":len(groups[label])})
        st.dataframe(pd.DataFrame(counts),hide_index=True,height=min(245,38+35*len(counts)),
                     column_config={"Working interpretation":st.column_config.TextColumn(width="large")})
    family = st.selectbox("Interpretation to examine",choices,format_func=lambda k:f"{k} ({len(groups[k])})")
    group = groups[family]
    a,b = st.columns([1,1.15],gap="large")
    with a:
        st.subheader("Perspectives in this group")
        i = st.radio("Choose a statement",range(len(group)),format_func=lambda i:f"{i+1}. {group[i][1]['perspective_en']}",
                     label_visibility="collapsed")
        p,r,auto = group[i]
        st.markdown("**Question for discussion**")
        st.write(r["decision_question_en"])
    with b:
        st.subheader("Source and interpretation")
        st.write(pa.redact(r["summary_en"]))
        if p["source_kind"]=="listening_account":
            st.caption(f"Listening · {p['source_record_key']} · {p['source_field']}")
        else:
            st.caption(f"{p['source_pdf']} · p. {int(p['source_page'])+1} · {p['source_record_key']}")
        with st.expander("Original passage and references"):
            st.text(pa.redact(p["text_es"]))
            st.caption(", ".join(p.get("legacy_claim_ids",[])) or p["source_record_key"])
        with st.expander("Saved AI extraction · technical detail"):
            for item in auto:
                st.write(pa.redact(item))
            if not auto:
                st.caption("No usable model extraction for this passage.")
            st.caption("The English reading and discussion question were prepared separately. No live AI request.")
    with st.expander("Compare interpretations and check shared sources"):
        table = [{"Interpretation":label,"Reading":pa.redact(row["summary_en"]),
            "Source":p.get("source_pdf") or p["source_record_key"],"Record":p["source_record_key"]}
            for label in choices for p,row,_ in groups[label]]
        st.dataframe(pd.DataFrame(table),hide_index=True)
        st.caption(f"Saved extraction run · {run or 'unavailable'} · No live AI request.")


def portfolio_test():
    from financial_layer.model import load_employment_spine
    from financial_layer.robust import load_robust_scenarios,compare_robust_portfolios
    st.header("Which package mix holds up across scenarios?")
    st.caption("Synthetic grants and 12-month paid-work transitions compared with usual activity. No probabilities are assigned to scenarios.")
    spine = load_employment_spine()
    inputs = load_robust_scenarios()
    names = inputs.set_index("scenario_id").scenario_name.to_dict()
    a,b = st.columns([1,2])
    budget = a.slider("Grant ceiling (million COP)",0,100,45,5,key="stress_budget",persist_state="session")
    selected = b.multiselect("Scenarios",list(names),default=list(names),format_func=names.get,key="stress_cases",persist_state="session")
    if not selected:
        st.info("Select at least one scenario.")
        return
    active = inputs[inputs.scenario_id.isin(selected)]
    rank,audit = compare_robust_portfolios(spine,active,budget*1_000_000)
    best = rank.iloc[0]
    st.subheader(f"Smallest worst shortfall · {best.portfolio}")
    st.write(f"{len(rank)} portfolios meet the ceiling in every selected scenario. The smallest worst shortfall is {best.worst_regret:.2f} additional transitions relative to the best affordable choice in each scenario. {int(rank.minimax_tie.sum())} portfolios share that result.")
    choice = st.selectbox("Inspect a feasible portfolio",rank.portfolio.tolist())
    chosen = rank[rank.portfolio.eq(choice)].iloc[0]
    packages = spine["packages"]
    for item in packages[packages.package_id.isin(chosen.package_ids.split(";"))].itertuples():
        st.write(f"**{item.package_id} · {item.package_name}** — {item.description}")
    if not chosen.package_ids:
        st.caption("Usual activity has zero incremental outcomes by definition. Its underlying employment rate is unknown.")
    df = audit[audit.portfolio.eq(choice)].copy()
    df["Scenario"] = df.scenario_id.map(names)
    df["Grant (million COP)"] = df.grant_cop/1e6
    st.dataframe(df[["Scenario","Grant (million COP)","transitions","scenario_best_transitions","regret"]].rename(
        columns={"transitions":"Additional transitions","scenario_best_transitions":"Scenario best","regret":"Shortfall"}).round(2),hide_index=True)
    with st.expander("Inspect package assumptions"):
        inputs_view = active.merge(packages[["package_id","package_name"]],on="package_id")
        st.dataframe(inputs_view[["scenario_name","package_name","cost_case","effect_case","effect_multiplier","rationale"]],hide_index=True)
    st.download_button("Download scenario comparison",df.to_csv(index=False),"comparison.csv","text/csv")

