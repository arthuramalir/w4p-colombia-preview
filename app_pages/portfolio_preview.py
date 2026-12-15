"""Ecosystem workspace and worked decisions."""
from copy import deepcopy
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import json

import altair as alt
import pandas as pd
import streamlit as st

from app_pages.impact_brief import start
from app_pages import care_governance as cg
from app_pages.care_example_model import CLAIMS
from app_pages.preview_cases import CASES, allocation, tourism, care_graph, go, KEEP

S = st.session_state
case = start()
if case == CASES[1]:
    tourism()
    st.stop()
if case == "Bayesian allocation":
    allocation()
    st.stop()


st.session_state.setdefault('preview_config', deepcopy(cg.DEFAULT_CONFIG))
st.session_state.setdefault('preview_option', 'O2')
st.session_state.setdefault('preview_view_note', '')
st.session_state.setdefault('preview_budget', 20.0)
cfg = st.session_state.preview_config
rows, trajectories = cg.option_results(cfg)
table = pd.DataFrame(rows)
affordable = [r for r in rows if r["grant_cop"] <= S.preview_budget * 1e6]
lead = min(affordable, key=lambda r: (-r["modeled_additional_work"], r["grant_cop"]))
if S.preview_option not in [r["option"] for r in affordable]:
    S.preview_option = lead["option"]
    S.pv_changed = True
selected = table.set_index("option").loc[S.preview_option]
h = cg.HYPOTHESES[cfg["hypothesis"]]
st.caption("NECOCLÍ   /   CARE & ACCESS   ·   Source-linked evidence and simulated outcomes")
st.header("What would help women enter paid work?")
if S.get("pv_target"):
    S.preview_stage = S.pop("pv_target")
S.setdefault("preview_stage","Overview")
stage = st.segmented_control("Care decision", ["Overview","Mapping & Listening","Simulation inputs","Compare options","Decide & review"],
                             required=True, key="preview_stage", label_visibility="collapsed", **KEEP)
if S.pop("pv_changed",False):
    st.info("The previous choice exceeds the ceiling. The leading affordable response is now selected. Review it before preparing a draft.")

if stage == "Overview":
    with st.container(border=True):
        st.caption("CARE DECISION · NECOCLÍ")
        st.write(cg.QUESTION)
        a,b = st.columns(2)
        a.button("Explore local evidence",on_click=go,args=("Mapping & Listening",),width="stretch")
        b.button("Set your assumptions",on_click=go,args=("Simulation inputs",),type="primary",width="stretch")
    st.subheader("Working choice")
    st.write("**"+selected["name"]+"** · "+h["label"])
    a,b,c=st.columns(3)
    a.metric("Grant needed",f"COP {selected.grant_cop/1e6:g}M")
    b.metric("Grant available",f"COP {S.preview_budget:g}M")
    c.metric("Additional paid work / 60",f"{selected.modeled_additional_work:+.1f}")
    st.caption("Illustrative grant allowances and modelled differences at 12 months compared with usual access.")
    st.button("Compare all three responses", on_click=go,args=("Compare options",))
    st.markdown("**What to check next**")
    st.write(h["test"])
    st.divider()
    st.subheader("Other decisions")
    for col, name, note in zip(st.columns(2), [CASES[1], CASES[-1]], ["Compare two local pilots for bookings and paid roles.","See when an uncertain view changes the funded mix across three hypothetical groups."]):
        with col, st.container(border=True,height="stretch"):
            st.write(note)
            st.button("Open "+name, on_click=S.__setitem__,args=("pv_case",name))
elif stage == "Mapping & Listening":
    st.subheader("Which explanation fits the evidence?")
    care_graph(rows,cfg,lead)
    st.subheader("Evidence behind the care question")
    evidence, actors, account, dates = cg.case_material()
    st.caption('Fixed case scope: Necoclí. The theme explorer below does not change the case or calibrate its model.')
    left, right = st.columns([3, 2])
    with left:
        for claim_id, label, explanation in CLAIMS:
            row = evidence[evidence.claim_id.eq(claim_id)].iloc[0]
            with st.container(border=True):
                st.markdown('**' + label + '**')
                st.write(explanation)
                with st.expander('Read source passage'):
                    st.write(row.source_sentence)
                    st.caption(f'{row.source_pdf} · PDF page {int(row.source_page) + 1} · {claim_id}')
    with right:
        st.markdown('**Mapped associations mentioned in the passage**')
        for name in cg.ACTORS.values():
            st.write(name)
        st.caption('Documented mentions establish a connection to the passage. Delivery capacity and partnership are unconfirmed.')
        st.markdown('**A competing explanation**')
        st.write(cg.HYPOTHESES['market']['evidence'])
        st.caption(cg.HYPOTHESES['market']['challenge'])
        with st.expander('Read the contrasting account'):
            st.write(account['retos_clean'])
            st.caption('Individual account #15 · Undated · Existing name redaction applied')
    st.divider()
    st.caption("Use Mapping and Listening to inspect evidence for your territory and theme.")
elif stage == 'Simulation inputs':
    with st.container(border=True):
        st.markdown('**Runnable model · Care and access in Necoclí**')
        st.write('Participation and perceived fairness over four quarters, plus a separate synthetic paid-work comparison at 12 months.')
        st.caption('Other desired outcomes can be recorded, but no new outcome model is inferred from your text.')
    st.subheader('Your working view')
    hypothesis = st.selectbox('Which explanation should this run explore?', list(cg.HYPOTHESES),
                              index=list(cg.HYPOTHESES).index(cfg['hypothesis']), format_func=lambda x: cg.HYPOTHESES[x]['label'])
    h = cg.HYPOTHESES[hypothesis]
    st.write('**Evidence context:** ' + h['evidence'])
    st.write('**Open challenge:** ' + h['challenge'])
    st.text_area('Why use this view? What evidence would change it?', key='preview_view_note', persist_state='session')
    st.caption('This explanation sets scenario assumptions. Open Bayesian allocation to test a numerical view in a separate cohort.')
    st.subheader('How delivery affects participation')
    st.markdown('**Access support × delivery → experienced improvement → participation**\n\n'
                '**Experienced improvement → perceived fairness → later participation**\n\n'
                '**Expectations above experienced improvement → lower perceived fairness**')
    st.caption('Fairness feeds into participation one step later. Participation does not feed back into fairness in this model. Values stay between 0 and 1.')
    with st.form('preview_inputs'):
        left, right = st.columns(2)
        with left:
            delivery = st.slider('Share of planned access improvement delivered', 0., 1., float(cfg['delivery']), .05)
            responsiveness = st.slider('How strongly experience improves fairness', 0., 1., float(cfg['responsiveness']), .05)
            feedback = st.slider('How strongly fairness changes later participation', 0., 1., float(cfg['feedback']), .05)
        with right:
            penalty = st.slider('How strongly unmet expectations reduce fairness', 0., 1., float(cfg['expectation_penalty']), .05)
            communication = st.slider('Expectation signal multiplier', 0., 2., float(cfg['communication_factor']), .1)
            lag = st.slider('Delivery starts after this many quarters', 0, 4, cfg['lag'])
        a, b = st.columns(2)
        cost = a.selectbox('Planning cost case', ['Low', 'Base', 'High'], index=['Low', 'Base', 'High'].index(cfg['cost_case']))
        missing = b.selectbox('Assumption about missing paid-work follow-up', ['Cautious', 'Central', 'Favourable'], index=['Cautious', 'Central', 'Favourable'].index(cfg['missing_case']))
        st.caption('Delivery and fairness inputs change participation/fairness only. Employment changes with the working hypothesis and missing-follow-up assumption. Cost case changes costs only.')
        if st.form_submit_button('Apply assumptions', type='primary'):
            st.session_state.preview_config = dict(cfg, hypothesis=hypothesis, delivery=delivery, responsiveness=responsiveness,
                feedback=feedback, expectation_penalty=penalty, communication_factor=communication, lag=lag, cost_case=cost, missing_case=missing)
            S.pv_target = "Compare options"
            st.rerun()
    if hypothesis != cfg['hypothesis']:
        st.info('The working view above is pending. Apply assumptions to update the comparison.')
    with st.expander('Exact option inputs used by the current run'):
        st.json({cg.OPTIONS[k]: cg.option_parameters(cfg, k) for k in cg.OPTIONS})

elif stage == 'Compare options':
    st.subheader('Which response fits your assumptions and resources?')
    st.write('**Applied working view:** ' + cg.HYPOTHESES[cfg['hypothesis']]['label'])
    st.caption('Synthetic comparison · Four-quarter participation/fairness trajectories; separate 12-month employment assumptions.')
    st.number_input('Illustrative grant ceiling (COP millions)', min_value=0., step=1., key='preview_budget', persist_state='session')
    st.markdown(f"**Leading affordable response · {lead['name']}**")
    st.caption("Highest modelled paid-work gain within budget. Lower cost breaks a tie. You can choose any affordable response.")
    for col, row in zip(st.columns(3), rows):
        with col, st.container(border=True, height='stretch'):
            with st.container():
                st.markdown('**' + row['name'] + '**')
            st.metric('Grant allowance', f"COP {row['grant_cop'] / 1e6:g}M")
            st.metric('Additional paid work / 60', f"{row['modeled_additional_work']:.1f}", help='Modeled additional paid-work outcomes per 60 assigned participants; synthetic assumptions.')
            st.caption(f"Missing-outcome range: {row['work_low'] + 0.:.1f} to {row['work_high'] + 0.:.1f}; not a confidence interval.")
            st.write('Within ceiling' if row['grant_cop'] <= st.session_state.preview_budget * 1e6 else 'Above ceiling')
    st.caption('O0 means no new package, not zero existing activity. Allowances exclude a complete training/evaluation/service budget. The ceiling checks affordability; it does not alter effects or optimise the choice.')
    st.selectbox('Working response to carry into the decision', [r['option'] for r in affordable], format_func=lambda x: cg.OPTIONS[x], key='preview_option', persist_state='session')
    st.button("Review this choice",type="primary",on_click=go,args=("Decide & review",))
    from app_pages.care_visuals import outcome_dots, cost_bars
    from app_pages.care_example_model import load_budget
    with st.expander("Compare spending and missing follow-up ranges"):
        package, cash = load_budget()
        st.plotly_chart(cost_bars(cash, package[f"cost_{cfg['cost_case'].lower()}_cop"]/package.cost_base_cop))
        st.plotly_chart(outcome_dots(rows,S.preview_budget))
    plan = st.expander("Price a separate service proposal with ACAMCOPAZ", on_change="rerun")
    if plan.open:
        from app_pages.care_planning import render_source_planning
        render_source_planning()
    plot = trajectories[trajectories.option.eq(st.session_state.preview_option)]
    for col, field, title in zip(st.columns(2), ['participation', 'perceived_fairness'], ['Participation', 'Perceived fairness']):
        with col:
            st.markdown('**' + title + '**')
            chart = alt.Chart(plot).mark_line(point=True).encode(x=alt.X('quarter:Q', title='Quarter after start'),
                y=alt.Y(field + ':Q', scale=alt.Scale(domain=[0, 1]), title='Synthetic 0–1 scale'),
                color='perspective:N', strokeDash='arm:N', tooltip=['quarter', 'perspective', 'arm', field]).properties(height=270)
            st.altair_chart(chart, width='stretch')
    st.caption('Perspectives A/B are invented model groups, not demographic groups or extracted Listening profiles.')
    with st.expander('Compare all three existing explanations'):
        sensitivity = []
        for key, h in cg.HYPOTHESES.items():
            variants, _ = cg.option_results(dict(cfg, hypothesis=key))
            for row in variants:
                sensitivity.append({'Working view': h['label'], 'Response': row['name'], 'Additional work / 60': row['modeled_additional_work'], 'Fairness A (pp)': row['fairness_a_pp'], 'Fairness B (pp)': row['fairness_b_pp']})
        st.dataframe(pd.DataFrame(sensitivity).round(2), hide_index=True, width='stretch')
    st.download_button('Download current comparison', table.to_csv(index=False), 'care_comparison.csv', 'text/csv')

elif stage == 'Decide & review':
    st.subheader('Make the reasoning reviewable')
    st.write('**Working response:** ' + cg.OPTIONS[st.session_state.preview_option])
    if selected.grant_cop > st.session_state.preview_budget * 1e6:
        st.warning('This response exceeds your illustrative grant ceiling. Record how this affects the draft decision.')
    st.write(h["label"])
    st.caption(f"COP {selected.grant_cop/1e6:g}M of {S.preview_budget:g}M · {cfg['cost_case']} costs · {cfg['missing_case']} follow-up assumption")
    st.write(h["test"])
    today = datetime.now(ZoneInfo('America/New_York')).date()
    with st.form('preview_decision'):
        owner = st.text_input('Responsible role')
        rationale = st.text_area('Why this response?')
        dissent = st.text_area('Disagreement and unresolved questions')
        disposition = st.selectbox('Draft status', ['Develop and price', 'Conditional pilot', 'Hold for evidence', 'Stop'])
        review_date = st.date_input('Next implementation review', value=today + timedelta(days=30), min_value=today)
        st.caption('Existing review criteria: completion gain ≥10 percentage points; follow-up ≥90%; fairness does not decline; lower employment bound is positive.')
        if st.form_submit_button('Prepare decision draft', type='primary'):
            try:
                context = {**S.impact_brief,
                           'working_view_rationale': st.session_state.preview_view_note, 'illustrative_ceiling_cop': st.session_state.preview_budget * 1e6}
                record = cg.decision_record(cfg, st.session_state.preview_option, rationale, owner, dissent, today.isoformat(),
                    review_date.isoformat(), cg.DEFAULT_CRITERIA, disposition, interpretation_notes=json.dumps(context, ensure_ascii=False))
                st.session_state.preview_record = record
                st.success('Decision draft prepared for download.')
            except ValueError as exc:
                st.error(str(exc))
    record = st.session_state.get('preview_record')
    if record:
        saved = json.loads(record["interpretation_notes"])
        if (record["config"] != cfg or record["selected_option"] != S.preview_option
                or saved["illustrative_ceiling_cop"] != S.preview_budget*1e6
                or any(saved.get(k) != v for k,v in S.impact_brief.items())
                or saved["working_view_rationale"] != S.preview_view_note):
            st.warning("The previous draft has different inputs. Prepare a new draft to export the current choice.")
            record = None
    if record:
        st.caption('Prepared snapshot: ' + record['selected_option'] + ' · ' + record['created_utc'] + '. Later input edits do not change this snapshot; prepare again to capture them.')
        st.download_button('Download decision draft', json.dumps(record, ensure_ascii=False, indent=2), 'impact_decision_draft.json', 'application/json')
    st.divider()
    st.subheader('What would make us revise a choice?')
    st.write('The existing worked review shows completion improving while fairness and follow-up disappoint. Its illustrative observations belong to the care-support option O2 only.')
    cycle = cg.worked_cycle()
    st.write(cycle['review']['conclusion'])
    with st.expander('Inspect the existing synthetic review'):
        st.json(cycle['review']['assessment'])
    st.download_button('Download the existing worked review cycle', json.dumps(cycle, ensure_ascii=False, indent=2), 'worked_care_review.json', 'application/json')
