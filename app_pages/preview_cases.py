"""Presentation helpers for the separate impact workspace."""
import ast
import csv
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from plotly.graph_objects import Figure
import streamlit as st

from app_pages.care_visuals import allocation_network, care_network, style
from app_pages import care_governance as cg
from financial_layer.integrated_portfolio import load_fixture, package_costs, run_allocation

ROOT = Path(__file__).resolve().parents[1]
S = st.session_state
KEEP = dict(persist_state="session")
CASES = ["Care & access", "Tourism", "Portfolio stress test", "Bayesian allocation"]


def show_switches(result):
    import plotly.express as px
    grid = pd.DataFrame(result["sensitivity_if_view_applied"]).sort_values("view_sd")
    if grid.portfolio.nunique() == 1:
        st.write(f"**{grid.portfolio.iloc[0]}** leads at all {len(grid)} tested levels of uncertainty.")
        return
    fig = px.scatter(grid,x="view_sd",y="portfolio",color="portfolio",
        labels={"view_sd":"Uncertainty in the care estimate (standard deviation in outcomes)",
                "portfolio":"Leading mix","expected_additional_outcomes":"Expected additional outcomes"},
        hover_data={"expected_additional_outcomes":":.2f"},
        color_discrete_sequence=["#527681","#bc327f","#4181bb","#409989"])
    fig.update_traces(marker_size=13)
    fig.update_layout(showlegend=False,height=230,margin=dict(t=15,b=0,l=0,r=0))
    fig.update_yaxes(type="category")
    st.plotly_chart(fig,alt="Leading portfolio at each tested standard deviation")
    st.caption("Each dot is a tested assumption. Smaller values give the new estimate more weight. The exact switching point between tests is unknown.")


def download(label, obj, filename):
    st.download_button(label, json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False),
                       filename + ".json", "application/json")


def go(stage):
    S.preview_stage = stage


def care_graph(rows, cfg, lead):
    fig, nodes = care_network(cfg["hypothesis"], rows, S.preview_budget, lead["option"])
    event = st.plotly_chart(fig, key="pv_network", on_select="rerun", selection_mode="points",
                            alt="Context, explanations, candidate responses and outcomes")
    st.caption("Solid lines show interpretations. Dotted lines show assumptions. Grey options exceed the budget. Green outlines show the active explanation and the leading affordable response.")
    points = event.selection.points
    pick = points[-1].get("customdata") if points else None
    if pick in nodes and S.get("pv_seen") != pick:
        S.pv_inspect = pick
    S.pv_seen = pick
    k = st.selectbox("Inspect a connection", list(nodes), key="pv_inspect",
                     format_func=lambda n: " · ".join(nodes[n][:2]))
    if k.startswith(("h:", "e:")):
        key = k.split(":")[1]
        h = cg.HYPOTHESES[key]
        st.write(h["evidence"])
        st.caption(h["challenge"])
        st.write(h["test"])
        if st.button("Compare under this explanation", type="primary"):
            S.preview_config = dict(cfg, hypothesis=key)
            S.pv_target = "Compare options"
            st.rerun()
    elif k in cg.OPTIONS:
        r = next(r for r in rows if r["option"] == k)
        st.write(f"{r['name']} · COP {r['grant_cop']/1e6:g}M · {r['modeled_additional_work']:+.1f} modelled paid-work outcomes per 60.")
    else:
        st.write("Paid work uses the pilot assumptions. Participation and fairness come from a separate four-quarter simulation.")


@st.cache_data
def tourism_material(source):
    # Read the original page's literal case data without running its UI.
    wanted = {"PILOTS", "BASELINE", "ACTIONS", "READINGS", "STUDY", "PLAN"}
    return {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in wanted}


def tourism():
    d = tourism_material((ROOT / "app_pages/necocli_tourism.py").read_text(encoding="utf-8-sig"))
    pilots = d["PILOTS"]
    st.caption("NECOCLÍ   /   TERRITORIAL PLANNING   ·   Illustrative pilot budgets")
    st.header("Where could tourism create paid roles?")
    st.write("Compare demand for bookable routes with access to paid shifts for rural women and young adults.")
    for col, p in zip(st.columns(2), pilots):
        with col, st.container(border=True, height="stretch"):
            st.subheader(p["name"])
            st.write(p["barrier"])
            st.markdown("**" + p["cost"].split(" · ")[0] + " · 8 weeks**")
    idx = st.radio("Pilot to develop", [0, 1], format_func=lambda i: pilots[i]["name"],
                   horizontal=True, key="pv_pilot", **KEEP)
    pilot = pilots[idx]
    section = st.segmented_control("Tourism planning", ["Pilot design", "Mapping & Listening", "Review plan"],
                                   default="Pilot design", required=True, key="pv_tour_section", **KEEP)
    if section == "Pilot design":
        st.subheader("What would we test?")
        st.write(pilot["test"])
        st.write(pilot["cost"])
        st.caption(pilot["evidence"])
        st.markdown("**When to continue or revise**")
        st.write(pilot["review"])
    elif section == "Mapping & Listening":
        st.write(pilot["evidence"])
        st.subheader("What operators report")
        for rid, (label, reading) in d["READINGS"].items():
            with st.expander(f"Account {rid} · {label}", expanded=f"#{rid}" in pilot["evidence"]):
                st.write(reading)
        st.subheader("Where the municipal plan meets existing initiatives")
        with (ROOT / "processed/protots.csv").open(encoding="utf-8-sig", newline="") as f:
            names = {int(row["id"]): row["name"].strip() for row in csv.DictReader(f)}
        for number, action, place, partners, years, cost, ids, note, page in d["ACTIONS"]:
            with st.expander(f"{number} · {action}"):
                st.write(note)
                st.write(" · ".join(f"#{i} {names.get(i, 'Record unavailable')}" for i in ids))
                st.write(place + " · " + partners)
                price = f"COP {cost:,}" if cost else "Unstated"
                st.caption(f"{d['PLAN']} · p. {page} · {years} yr · {price} in the 2022 plan. Historical reference only.")
        with st.expander("Regional indicators from Grupo Social"):
            st.dataframe(pd.DataFrame(d["BASELINE"], columns=["Indicator", "Year", "Necoclí", "Urabá Norte", "Urabá", "Source"]), hide_index=True)
            st.caption("Transcribed context. Years and definitions vary by indicator.")
        st.page_link("app_pages/necocli_tourism.py", label="Inspect original accounts and source table")
    else:
        st.subheader("What would justify continuing?")
        st.write(pilot["review"])
        st.caption("Track bookings and pilot-funded shifts separately from commercial repeat work. Record eligibility, contact and paid-work status at 12 months.")
        brief("tour" + str(idx), {"pilot": pilot, "basis": "Proposed pilot with illustrative costs", "territory": "Necoclí"})


def brief(prefix, payload):
    role = st.text_input("Responsible role", key=prefix+"role", **KEEP)
    note = st.text_area("Reasoning, dissent and next evidence to collect", key=prefix+"note", **KEEP)
    day = st.date_input("Next review", date.today()+timedelta(days=30), key=prefix+"date", **KEEP)
    draft = dict(payload, impact_brief=S.impact_brief, responsible_role=role, reasoning=note, review_date=day.isoformat(),
                 funding_authorization=False, status="Discussion draft")
    if day < date.today():
        st.warning("Choose a current or future review date.")
        return
    download("Download discussion draft", draft, prefix+"_draft")


@st.cache_data(max_entries=32, show_spinner=False)
def calculate(fixture, budget, view, sd, enabled):
    return run_allocation(fixture, round(budget * 1e6), view, sd, enabled)


def allocation():
    f = load_fixture()
    names = {p["id"]: p["name"] for p in f["packages"]}
    costs = package_costs(f)
    st.caption("PORTFOLIO SIMULATION   /   SYNTHETIC   ·   12 months")
    st.header("Would a new view change the allocation?")
    st.write("Maximise additional paid-work outcomes within a grant budget. Training with and without care serve the same group. Enterprise and market support each serve another group of 60.")
    with st.container(border=True):
        a, b, c = st.columns(3)
        budget = a.slider("Grant budget · COP millions", 0., 70., f["budget_cop"]/1e6, 1., key="pv_grant", **KEEP)
        q = b.slider("Extra outcomes from care / 60", -10., 20., float(f["view"]["mean"]), .5, key="pv_view", **KEEP)
        sd = c.slider("Uncertainty · standard deviation", .2, 10., float(f["view"]["sd"]), .1, key="pv_sd", **KEEP)
        enabled = st.checkbox("Apply this view", value=True, key="pv_apply", **KEEP)
        st.caption("The view compares training with care against training alone. Smaller uncertainty gives it more weight. Listening motivates the question. The numbers are hypothetical.")
    r = calculate(f, budget, q, sd, enabled)
    prior, post = r["prior_portfolios"][0], r["posterior_portfolios"][0]
    def name(row):
        return " + ".join(names[k] for k in row["package_ids"]) or "Continue existing activity"
    for col, label, row in zip(st.columns(2), ["Initial allocation", "Updated allocation" if enabled else "View switched off"], [prior, post]):
        with col, st.container(border=True, height="stretch"):
            st.caption(label.upper())
            st.subheader(name(row))
            st.metric("Expected additional paid-work outcomes", f"{row['expected_additional_outcomes']:.2f}")
            st.write(f"COP {row['grant_cop']/1e6:g}M used · {row['unallocated_cop']/1e6:g}M left")
            st.caption(f"Parameter uncertainty (SD) {row['parameter_sd']:.2f} outcomes")
    baseline = next(x for x in r["posterior_portfolios"] if x["package_ids"] == prior["package_ids"])
    gain = post["expected_additional_outcomes"]-baseline["expected_additional_outcomes"]
    st.markdown(f"**{gain:+.2f} expected outcomes from reallocating** compared with keeping the initial mix under the same updated assumptions.")
    st.caption(f"The assumed benefit of adding care moves from {r['underlying_prior_mean'][1]:g} to {r['underlying_posterior_mean'][1]:.2f} per 60. The rule favours lower spending on a tie. Uncertainty carries no separate penalty.")
    section = st.segmented_control("Portfolio detail", ["Funding mix", "Sensitivity", "Review & export"], required=True,
                                   default="Funding mix", key="pv_bay_section", **KEEP)
    if section == "Funding mix":
        chart = Figure()
        for k, label in names.items():
            chart.add_bar(name=label, y=["Initial", "Updated"], x=[costs[k]/1e6 if k in row["package_ids"] else 0 for row in [prior, post]], orientation="h")
        chart.add_bar(name="Unallocated", y=["Initial","Updated"], x=[x["unallocated_cop"]/1e6 for x in [prior,post]], orientation="h", marker_color="#cdd3ce")
        style(chart,270)
        chart.update_layout(barmode="stack", xaxis_title="Grant · COP millions", yaxis_autorange="reversed", legend=dict(orientation="h",y=-.32))
        st.plotly_chart(chart, alt="Before and after grant distribution including unused funds")
        with st.expander("Which groups would each package reach?"):
            st.plotly_chart(allocation_network(f,r,True), alt="Hypothetical cohorts and package eligibility")
            st.caption("Green indicates funded after updating. Orange indicates previously funded only. These links describe eligibility in this example.")
        with st.expander("Compare every affordable combination"):
            st.dataframe(pd.DataFrame([{"Combination":name(x),"Grant (COP M)":x["grant_cop"]/1e6,"Additional outcomes":round(x["expected_additional_outcomes"],2),"Parameter SD":round(x["parameter_sd"],2)} for x in r["posterior_portfolios"]]),hide_index=True)
    elif section == "Sensitivity":
        st.subheader("When does the preferred mix change?")
        show_switches(r)
        st.caption("Each row starts from the same initial assumptions and applies the view, even when the switch above is off.")
        st.dataframe(pd.DataFrame([{"View SD":round(x["view_sd"],3),"Leading mix":x["portfolio"],"Expected additional outcomes":round(x["expected_additional_outcomes"],2)} for x in r["sensitivity_if_view_applied"]]),hide_index=True)
        st.write(" · ".join(k+" = "+v for k,v in names.items()))
        st.write(f["view"]["revision_question"])
    else:
        st.write(f["view"]["revision_question"])
        brief("allocation", {"calculation":r, "basis":"Synthetic Bayesian allocation"})
        download("Download full calculation",r,"allocation")

