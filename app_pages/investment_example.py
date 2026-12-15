"""Worked governance cycle inside the existing governance dashboard."""
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import sys

import altair as alt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from app_pages.care_governance import (
    CASE_ID, QUESTION, ACTORS, OPTIONS, HYPOTHESES, DEFAULT_CONFIG,
    ILLUSTRATIVE_OBSERVATIONS, case_material, evidence_snapshot, option_results,
    option_parameters, decision_record, review_record, worked_cycle, save_record, saved_records,
    assess_review,
)
from app_pages.care_example_model import CLAIMS, PILOT, load_budget
from app_pages.research_ui import listening_record

for key, value in DEFAULT_CONFIG.items():
    st.session_state.setdefault('care_' + key, value)
view = st.radio('Care case view', ['Presentation', 'Full working case'], horizontal=True, key='care_page_view')
if view == 'Presentation':
    from app_pages.care_interactive import render_interactive_demo as render_demo
    render_demo()
    st.stop()

st.caption("WORKED GOVERNANCE CASE · NECOCLÍ · " + CASE_ID)
st.title("Care and access: from evidence to a reviewable decision")
st.write(QUESTION)
with st.expander('Semantic basis of the care scenario'):
    from semantic_pipeline.layer import load_layer, care_semantics
    from app_pages.nested_semantic_ui import corpus_snapshot
    from file_fingerprint import fingerprint
    semantic_paths = ['analysis/embeddings/claims_index.csv', 'analysis/semantic_evidence.csv',
                      'analysis/semantic_evaluation/passages.jsonl', 'semantic_pipeline/data/perspective_readings.json', 'redact_names.json']
    care_graph = corpus_snapshot(tuple((p, fingerprint(ROOT / p)) for p in semantic_paths))
    care_input = care_semantics(care_graph)
    st.write(care_input.get('hypothesis_links', {}))
    st.caption('Source-linked care interpretation and competing scenario mechanisms. Set numerical effects through the scenario controls.')
    st.download_button('Download care semantic input', json.dumps(care_input, ensure_ascii=False, indent=2),
                       'care_semantic_input.json', 'application/json')
st.link_button('Inspect the nested care perspective',
               '/nlp-comparison?nlp_view=Nested+perspectives&nested_perspective=care')
st.caption("Mapping + Listening → competing interpretations → options → draft decision → follow-up and revision. "
           "This case has its own fixed evidence scope; the shared study filters do not change it.")
evidence, actors, account, source_dates = case_material()
records, record_errors = saved_records()
cycle = worked_cycle()
st.session_state.setdefault("care_config", deepcopy(DEFAULT_CONFIG))
for key, value in DEFAULT_CONFIG.items():
    st.session_state.setdefault("care_" + key, value)

from app_pages.care_idea_graph import render_care_idea_graph
idea_config = {key: st.session_state['care_' + key] for key in DEFAULT_CONFIG}
idea_bridge = render_care_idea_graph(idea_config)
from app_pages.care_presentation import render_comparison
render_comparison(idea_config)
st.download_button('Download ideas and model-view register', json.dumps(idea_bridge, ensure_ascii=False, indent=2),
                   'care_semantic_model_bridge.json', 'application/json', key='care_bridge_download')

with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    c1.metric("Documents + individual account", "2 + 1")
    c2.metric("Mapped associations", "3")
    c3.metric("Actual pilot / outcome review", "None yet")
    st.write("**Question today:** what should be developed and tested, by whom, and what would make the group revise its choice?")
    st.caption("Four source passages ground the care question. Account #15 challenges a care-only explanation; "
               "it is not linked to the same women. All option effects and worked follow-up results are invented.")
    st.download_button("Download the complete worked cycle", json.dumps(cycle, ensure_ascii=False, indent=2).encode(),
                       "care_governance_WORKED_REHEARSAL.json", "application/json", key="care_cycle_export")

if record_errors:
    st.warning("Some local records could not be verified: " + "; ".join(record_errors))
phase = st.tabs(["1 · Mapping + Listening", "2 · Interpret together", "3 · Compare options", "4 · Decision record", "5 · Review & revise"],
                key="care_phase", on_change="rerun")

with phase[0]:
    if phase[0].open:
        st.subheader("What connects the mapped organizations to the listening evidence?")
        st.write("Three associations are explicitly named in the care-barrier passage and also exist as organization nodes in Mapping. "
                 "That is a source-supported mention, not evidence that they can provide care services.")
        graph = go.Figure()
        for y in [.8, .5, .2]:
            graph.add_trace(go.Scatter(x=[.1, .83], y=[.5, y], mode="lines", line=dict(color="#9a968a", width=2),
                                      showlegend=False, hoverinfo="skip"))
        graph.add_trace(go.Scatter(x=[.1, .83, .83, .83], y=[.5, .8, .5, .2], mode="markers+text",
                                  text=["Listening report<br>13 Jun 2026", "ASITAPUR", "ACAMCOPAZ", "ECOSOSTENIBLE"],
                                  textposition=["bottom center", "top center", "top center", "bottom center"],
                                  marker=dict(size=[28, 22, 22, 22], color=["#bb5a38", "#4e6e58", "#4e6e58", "#4e6e58"]),
                                  hovertemplate="%{text}<extra></extra>", showlegend=False))
        graph.update_layout(height=270, xaxis=dict(visible=False, range=[-.2, 1.15]), yaxis=dict(visible=False, range=[0, 1]),
                            margin=dict(l=35, r=35, t=20, b=20), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(graph, width="stretch", config={"displayModeBar": False})
        st.caption("Each line means named in the same care-barrier passage. It is not a collaboration, funding or influence edge.")
        mapped = pd.DataFrame([{"Organization": ACTORS[row.node_id], "Mapping ID": row.node_id} for row in actors.itertuples()])
        st.dataframe(mapped, hide_index=True, width="stretch")
        with st.expander("Full organization names from Mapping"):
            for row in actors.itertuples(): st.write(f"**{ACTORS[row.node_id]}** · {row.label} · `{row.node_id}`")
        for claim_id, label, explanation in CLAIMS:
            row = evidence[evidence.claim_id.eq(claim_id)].iloc[0]
            st.markdown(f"**{label}** — {explanation}")
            with st.expander("Source quotation and provenance · " + claim_id, expanded=claim_id == "batch_03_p24-35:75"):
                st.markdown("> " + " ".join(row.source_sentence.split()))
                key = f"{row.source_endpoint}:{int(row.source_record_id)}"
                st.caption(f"{key} · source record date {source_dates.get(key, 'unknown')} · {row.source_pdf} · "
                           f"PDF viewer page {int(row.source_page) + 1} · {claim_id}")
                if claim_id == "batch_07:12": st.caption("Saved PDF extraction splits some Spanish words across lines; the wording above preserves those source fragments.")
        st.info("Desk review: the organization names and quotations were checked against saved source records. "
                "Three passages share one listening report; the co-creation proposal is from a 2024 record and precedes the 2026 report. "
                "This is not evidence that one caused the other. No participant sensemaking session or provider agreement has occurred.")
        st.subheader("A contrasting individual account")
        listening_record(pd.Series(dict(account, record_id=15, record_key="perceptions:15", event_date=pd.NaT)))
        st.caption("Account #15 describes capital, sales, connectivity, municipal support and road-access issues. "
                   "It is undated and supports a broader-constraints hypothesis, not a claim about the care report's participants.")
        st.download_button("Download the four documentary sources", evidence.to_csv(index=False).encode(),
                           "care_case_documentary_evidence.csv", "text/csv", key="care_evidence_export")
        links = st.columns(3)
        with links[0]: st.page_link("app_pages/ecosystem_brief.py", label="Open Mapping")
        with links[1]: st.page_link("app_pages/perceptions.py", label="Open Listening")
        with links[2]: st.page_link("app_pages/structure_story.py", label="Open Structure & Story")

with phase[1]:
    if phase[1].open:
        st.subheader("What are the competing interpretations?")
        st.caption("These are desk-review hypotheses. Agreement, participant validation and intervention effectiveness are not assumed.")
        for key, h in HYPOTHESES.items():
            with st.container(border=True):
                st.markdown("**" + h["label"] + "**")
                st.write("Evidence / reasoning: " + h["evidence"])
                st.write("What challenges it: " + h["challenge"])
                st.write("What would distinguish it: " + h["test"])
        st.subheader("Carry disagreement forward")
        st.text_area("Working interpretation and open questions", key="care_interpretation_notes", persist_state="session",
                     placeholder="What do participants and delivery partners agree on, contest, or still need to establish?")
        st.caption("Notes remain a researcher's record of interpretation. They do not establish that a discussion took place.")
        st.write("**People to involve:** women who attend and women who cannot; the named associations; training providers; "
                 "potential care providers; and the programme team responsible for access and evaluation. No role is assigned by this page.")

with phase[2]:
    if phase[2].open:
        st.subheader("Compare three responses under explicit assumptions")
        st.info("SYNTHETIC COMPARISON · budgets are planning allowances; employment comes from invented pilot counts; "
                "opinion responses come from the existing toy mechanism. No option is a measured treatment effect or an authorized investment.")
        cols = st.columns(3)
        with cols[0]: st.selectbox("Working hypothesis", list(HYPOTHESES), format_func=lambda k: HYPOTHESES[k]["label"], key="care_hypothesis", persist_state="session")
        with cols[1]: st.selectbox("Missing employment outcomes", ["Cautious", "Central", "Favourable"], key="care_missing_case", persist_state="session")
        with cols[2]: st.selectbox("Planning cost case", ["Low", "Base", "High"], key="care_cost_case", persist_state="session")
        with st.expander("Opinion and implementation assumptions"):
            for key, label in [("delivery", "Delivery realization"), ("responsiveness", "Fairness response to experience"),
                               ("expectation_penalty", "Unmet-expectation penalty"), ("feedback", "Opinion feedback into participation")]:
                st.slider(label, 0., 1., step=.05, key="care_" + key, persist_state="session")
            st.slider("Communication / expectation multiplier", 0., 2., step=.1, key="care_communication_factor", persist_state="session")
            st.slider("Implementation lag (quarters)", 0, 4, key="care_lag", persist_state="session")
        config = {key: st.session_state["care_" + key] for key in DEFAULT_CONFIG}
        st.session_state.care_config = config
        rows, trajectories = option_results(config)
        table = pd.DataFrame(rows)
        display = pd.DataFrame({"Response": table.option + " · " + table.name, "Grant (COP M)": table.grant_cop / 1e6,
                                "Work / 60": table.modeled_additional_work,
                                "Work range": [f"{lo + 0.:.1f} to {hi + 0.:.1f}" for lo, hi in zip(table.work_low, table.work_high)],
                                "Fairness A (pp)": table.fairness_a_pp, "Fairness B (pp)": table.fairness_b_pp})
        st.dataframe(display.round(2), hide_index=True, width="stretch", row_height=58,
                     column_config={"Response": st.column_config.TextColumn(width="medium"),
                                    **{name: st.column_config.NumberColumn(format="%.2f", width="small") for name in ["Grant (COP M)", "Work / 60", "Fairness A (pp)", "Fairness B (pp)"]},
                                    "Work range": st.column_config.TextColumn(width="small")})
        st.caption("Work / 60 = modeled additional paid-work outcomes per 60 assigned participants. Work range = missing-outcome sensitivity. "
                   "Fairness A/B = modeled Decision minus Baseline at quarter 4, in percentage points (pp).")
        st.caption("O0 is the incremental no-new-package alternative; existing training and outcomes are not zero. "
                   "O1 uses four non-care lines from A2 (COP 10M at base); O2 uses all A2 lines (COP 14M). "
                   "Training, evaluation and full care-service provision still need separate costing. Low/high costs are proportional planning sensitivities.")
        st.caption("Employment: the invented O2 pilot contrast is multiplied by an explicitly invented option/hypothesis factor. "
                   "Its low/high columns vary all missing work outcomes; they are not confidence intervals. "
                   "Opinion: access and expectation inputs change with the option and hypothesis; A/B are invented perspectives, not demographic or listening profiles.")
        implications = {
            "care": "Under this hypothesis, the added care offer is assumed to improve access and paid-work outcomes more than timing/transport alone. Its additional cost still needs justification.",
            "coordination": "Under this hypothesis, O1 and O2 have the same assumed employment benefit. O1 costs less; O2's larger expectation signal can also change fairness. The added care offer needs a separate reason.",
            "market": "Under this hypothesis, both packages can improve participation while producing no additional paid-work outcomes. Better access alone does not resolve the proposed market/capital constraint.",
        }
        st.write("**What this assumption changes:** " + implications[config["hypothesis"]])
        option = st.selectbox("Inspect one option's mechanisms", list(OPTIONS), index=2, format_func=lambda k: k + " · " + OPTIONS[k], key="care_inspect_option", persist_state="session")
        selected = trajectories[trajectories.option.eq(option)]
        charts = st.columns(2)
        for col, field, label in [(charts[0], "participation", "Material · participation"), (charts[1], "perceived_fairness", "Opinion · perceived fairness")]:
            with col:
                st.markdown("**" + label + "**")
                figure = alt.Chart(selected).mark_line(strokeWidth=2).encode(
                    x=alt.X("quarter:Q", title="Quarter after start", axis=alt.Axis(tickMinStep=1)),
                    y=alt.Y(f"{field}:Q", title="Synthetic 0–1 scale", scale=alt.Scale(domain=[0, 1])),
                    color=alt.Color("perspective:N", title=None, legend=alt.Legend(orient="bottom", direction="horizontal")),
                    strokeDash=alt.StrokeDash("arm:N", title=None, legend=alt.Legend(orient="bottom", direction="horizontal")),
                    tooltip=["perspective", "arm", "quarter", alt.Tooltip(field, format=".3f")]).properties(height=340)
                st.altair_chart(figure, width="stretch")
        with st.expander("Trace inputs to existing modules"):
            package, cash = load_budget()
            st.dataframe(cash[["description", "amount_base_cop"]], hide_index=True)
            st.dataframe(PILOT, hide_index=True)
            st.json({"option_parameters": option_parameters(config, option), "employment_multipliers": HYPOTHESES[config["hypothesis"]]["work_multiplier"]})
            st.caption("Participation/fairness and paid-work counts are separate synthetic modules; their values are not added into a single score. "
                       "Under the market-constraint hypothesis, employment gains are assumed zero even if modeled participation improves.")
            st.page_link("app_pages/financial_layer.py", label="Inspect existing costs & packages")
            st.page_link("app_pages/employment_outcome.py", label="Inspect employment measurement")
            st.page_link("app_pages/experiments.py", label="Inspect the opinion mechanism")

with phase[3]:
    if phase[3].open:
        st.subheader("Record a choice, its reasoning and the conditions for revision")
        st.caption("A saved record is a local research draft. It does not assign a provider, approve expenditure or imply stakeholder agreement.")
        config = deepcopy(st.session_state.care_config)
        st.write("**Comparison being recorded:** " + HYPOTHESES[config["hypothesis"]]["label"] + " · " + config["missing_case"] + " missing-outcome case · " + config["cost_case"] + " costs")
        st.caption("Edit these inputs in Compare options first. Saving freezes this comparison and the review criteria together.")
        with st.form("care_decision_form"):
            option = st.selectbox("Chosen response", list(OPTIONS), index=2, format_func=lambda k: k + " · " + OPTIONS[k], key="care_decision_option")
            disposition = st.selectbox("Draft disposition", ["Develop and price", "Conditional pilot", "Hold for evidence", "Stop"], key="care_disposition")
            rationale = st.text_area("Why this response?", value="Develop and price a response to the reported care/access barrier. Establish preferences, provider capacity and the full budget before delivery.", key="care_rationale")
            owner = st.text_input("Responsible person or role for this draft", placeholder="Enter the role responsible for resolving the next steps", key="care_owner")
            dissent = st.text_area("Dissent and competing interpretations", value="Timing and transport may be enough; market and capital constraints may limit the employment benefit.", key="care_dissent")
            a, b = st.columns(2)
            with a: decision_day = st.date_input("Draft decision date", date(2026, 11, 1), key="care_decision_date")
            with b: next_review = st.date_input("Next implementation review", date(2026, 12, 1), key="care_next_review")
            st.markdown("**Owner-set review criteria · planning values, not external standards**")
            c1, c2, c3 = st.columns(3)
            with c1: completion = st.number_input("Minimum completion gain (pp)", 0., 100., 10., key="care_criterion_completion")
            with c2: followup = st.number_input("Minimum follow-up (%)", 0., 100., 90., key="care_criterion_followup")
            with c3: fairness = st.number_input("Minimum fairness change (pp)", -100., 100., 0., key="care_criterion_fairness")
            bound = st.checkbox("Require a positive employment lower bound before expansion", value=True, key="care_criterion_bound")
            st.caption("The next implementation review checks design, providers and costs. Paid-work review occurs at 12 months. "
                       "Record completion, follow-up completeness, work status, fairness and whose accounts are missing.")
            submitted = st.form_submit_button("Save local decision draft", type="primary")
        if submitted:
            try:
                criteria = {"min_completion_gain": completion / 100, "min_followup": followup / 100,
                            "min_fairness_change": fairness / 100, "employment_bound_must_be_positive": bound}
                record = decision_record(config, option, rationale, owner, dissent, decision_day.isoformat(), next_review.isoformat(), criteria, disposition,
                                         interpretation_notes=st.session_state.get("care_interpretation_notes", ""))
                save_record(record)
                st.session_state.care_saved_id = record["record_id"]
                st.success("Saved an immutable local research draft. It is now available in Review & revise and on Home.")
                records, record_errors = saved_records()
            except (ValueError, OSError) as exc:
                st.error(str(exc))
        if st.session_state.get("care_saved_id"):
            latest = next((r for r in records if r["record_id"] == st.session_state.care_saved_id), None)
            if latest:
                st.download_button("Download saved decision draft", json.dumps(latest, ensure_ascii=False, indent=2).encode(),
                                   latest["record_id"] + ".json", "application/json", key="care_decision_download")
        st.caption("Open conditions: participant interpretation; provider agreement; full training/evaluation/delivery budget; "
                   "follow-up and opinion instruments. These remain unresolved when a draft is saved.")

with phase[4]:
    if phase[4].open:
        st.subheader("Review the decision against the criteria saved with it")
        decisions = {r["record_id"]: r for r in records if r["kind"] == "decision"}
        pick = st.selectbox("Decision to review", ["Worked rehearsal"] + list(decisions),
                            format_func=lambda k: "Worked rehearsal · hypothetical 12-month review" if k == "Worked rehearsal" else
                            k[:8] + " · " + decisions[k]["disposition"] + " · " + OPTIONS[decisions[k]["selected_option"]], key="care_review_parent")
        parent = cycle["decision"] if pick == "Worked rehearsal" else decisions[pick]
        st.write("**Original reasoning:** " + parent["rationale"])
        st.caption(f"Draft date {parent['decision_date']} · next implementation review {parent['next_review']} · "
                   f"12-month checkpoint {parent['outcome_checkpoint']}. The criteria below come from this saved record, not today's option controls.")
        if parent["evidence"]["fingerprints"] != evidence_snapshot():
            st.warning("Evidence or model files have changed since this draft. The saved assumptions are preserved; reassess the source changes before revising it.")
        if parent["selected_option"] != "O2":
            st.info("No worked outcome observations exist for this option. The illustrative follow-up describes O2 only. "
                    "Its outcomes cannot be assigned to usual access or the timing/transport option.")
        else:
            st.info("SYNTHETIC FOLLOW-UP · the review dated November 2027 is a future rehearsal. No pilot or review has occurred. "
                    "The work counts are the existing invented pilot; the fairness panel is an additional invented measurement example.")
            preset = st.selectbox("Illustrative follow-up", ["Completion improves; fairness and follow-up disappoint", "No observations yet"], key="care_review_observations")
            observations = deepcopy(ILLUSTRATIVE_OBSERVATIONS) if preset.startswith("Completion") else None
            assessment = assess_review(parent["review_criteria"], observations)
            if observations:
                c1, c2, c3 = st.columns(3)
                c1.metric("Completion gain", "+23.3 pp")
                c2.metric("Follow-up reached", "98 / 120")
                c3.metric("Matched fairness rating change", "−5 pp")
                st.caption("Fairness: 20 hypothetical matched responses, mean normalized rating 0.45 → 0.40. "
                           "This is not a population estimate or a calibration of model perspectives A/B.")
                checks = pd.DataFrame(assessment["checks"])
                checks["Observed (synthetic)"] = checks.value.map(lambda value: f"{100 * value:.1f}%" )
                checks["Saved criterion"] = checks.threshold.map(lambda value: f"≥ {100 * value:.1f}%")
                checks.loc[0, "Saved criterion"] = f"≥ {100 * parent['review_criteria']['min_completion_gain']:.1f} pp"
                checks.loc[2, "Saved criterion"] = f"≥ {100 * parent['review_criteria']['min_fairness_change']:.1f} pp"
                for idx in [0, 2, 3]: checks.loc[idx, "Observed (synthetic)"] = f"{100 * checks.loc[idx, 'value']:.1f} pp"
                checks.loc[3, "Saved criterion"] = "> 0 pp" if parent["review_criteria"]["employment_bound_must_be_positive"] else "Not required"
                checks["Result"] = checks.passes.map({True: "Meets criterion", False: "Needs revision / unresolved"})
                if not parent["review_criteria"]["employment_bound_must_be_positive"]: checks.loc[3, "Result"] = "Not required"
                st.dataframe(checks[["question", "Observed (synthetic)", "Saved criterion", "Result"]].rename(columns={"question": "Review question"}), hide_index=True, width="stretch")
                st.caption("Employment contrast allowing all missing outcomes to differ: −8.3 to +28.3 percentage points. "
                           "This interval addresses missing outcomes only; it does not establish causality or sampling precision.")
            st.markdown("**" + assessment["status"] + "**")
            st.write(assessment["recommendation"])
            with st.form("care_review_form"):
                reviewer = st.text_input("Reviewer person or role", key="care_reviewer")
                day = st.date_input("Illustrative outcome-review date", date.fromisoformat(parent["outcome_checkpoint"]) + timedelta(days=14), key="care_review_day")
                conclusion = st.text_area("Revision, remaining disagreement and next action", value=assessment["recommendation"], key="care_review_conclusion")
                renewed_question = st.text_area("Next question for Mapping + Listening",
                                               value="Why did perceived fairness fall despite higher completion? Whose accounts and work-status follow-ups are missing, and what delivery changes do participants prefer?",
                                               key="care_review_question")
                save_review = st.form_submit_button("Save linked review record", disabled=observations is None)
            if save_review:
                try:
                    review = review_record(parent, observations, reviewer, day.isoformat(), conclusion, next_question=renewed_question)
                    if pick == "Worked rehearsal": save_record(parent)
                    save_record(review)
                    records, record_errors = saved_records()
                    st.success("Saved a linked synthetic review. The original draft and its thresholds remain unchanged.")
                    st.download_button("Download linked review", json.dumps(review, ensure_ascii=False, indent=2).encode(),
                                       review["record_id"] + ".json", "application/json", key="care_review_download")
                except (ValueError, OSError) as exc:
                    st.error(str(exc))
        st.subheader("Local case history")
        if records:
            history = pd.DataFrame([{"Record": r["record_id"], "Kind": r["kind"], "Mode": r["mode"],
                                     "Parent": r.get("parent_record_id", ""), "Saved UTC": r["created_utc"]} for r in records])
            st.dataframe(history, hide_index=True, width="stretch")
            chosen = st.selectbox("Inspect saved record", [r["record_id"] for r in records], key="care_history_record")
            saved = next(r for r in records if r["record_id"] == chosen)
            with st.expander("Full record and source fingerprints"): st.json(saved)
            st.download_button("Download selected record", json.dumps(saved, ensure_ascii=False, indent=2).encode(),
                               chosen + ".json", "application/json", key="care_history_download")
        else:
            st.caption("No local record saved yet. The complete worked cycle above is still available as a download.")
        st.caption("This closes the worked cycle: retain the evidence, compare assumptions, record the choice and dissent, "
                   "check the saved criteria, and document why the response should change.")
        st.markdown("**Return to Mapping + Listening:** check delivery arrangements and who was reached; listen to participants and people "
                    "who were excluded; recover missing work-status follow-ups. Test the fairness explanation before choosing a revised response.")
        left, right = st.columns(2)
        with left: st.page_link("app_pages/ecosystem_brief.py", label="Return to Mapping")
        with right: st.page_link("app_pages/perceptions.py", label="Return to Listening")
