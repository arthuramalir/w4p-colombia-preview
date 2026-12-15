"""End-user walkthrough of an illustrative ecosystem funding decision."""
import json

import pandas as pd
import streamlit as st

from app_pages.care_governance import DEFAULT_CONFIG, HYPOTHESES, option_results
from app_pages.care_example_model import load_evidence


def apply_explanation():
    st.session_state['care_hypothesis'] = st.session_state['care_demo_explanation']


def reset_demo():
    for key, value in DEFAULT_CONFIG.items():
        st.session_state['care_' + key] = value
    st.session_state['care_demo_explanation'] = DEFAULT_CONFIG['hypothesis']
    st.session_state['care_demo_budget'] = 14.
    st.session_state.pop('care_demo_last', None)
    st.session_state.pop('care_demo_previous', None)


def render_text_demo():
    st.caption('ILLUSTRATIVE PORTFOLIO DECISION · NECOCLÍ, COLOMBIA')
    st.title('What should we fund to help women access training and paid work?')
    st.write('Compare additional support for existing activities, examine competing explanations, '
             'and define what to learn before expanding funding.')
    st.info('Demonstration: the care barrier is documented. All costs, pilot counts and employment effects '
            'below are synthetic. The example demonstrates a decision process, not a funding recommendation.')
    st.button('Reset demonstration', on_click=reset_demo)

    cfg = {k: st.session_state.get('care_' + k, v) for k, v in DEFAULT_CONFIG.items()}
    rows, _ = option_results(cfg)
    by_id = {r['option']: r for r in rows}
    titles = {'O0': 'Continue current activity', 'O1': 'Improve timing & transport', 'O2': 'Add care to the same support'}
    st.subheader('Calculated funding result')
    budget = st.number_input('Additional grant available (COP millions)', min_value=0., value=14., step=1., key='care_demo_budget')
    feasible = [r for r in rows if r['grant_cop'] <= budget * 1e6]
    leading = sorted(feasible, key=lambda r: (-r['modeled_additional_work'], r['grant_cop']))[0]
    st.success('Result under the active assumptions: ' + titles[leading['option']])
    st.caption('Decision rule: choose the affordable alternative with the largest modelled employment gain; '
               'if gains tie, choose the smaller grant. One alternative is selected for the same hypothetical cohort. '
               'This rule evaluates employment only; it does not value other benefits or establish a field recommendation.')
    a, b, c = st.columns(3)
    a.metric('Funding used', f"COP {leading['grant_cop']/1e6:g}M")
    b.metric('Modelled additional paid work / 60', f"{leading['modeled_additional_work']:.2f}")
    c.metric('Unallocated grant', f"COP {budget-leading['grant_cop']/1e6:g}M")
    if leading['modeled_additional_work'] > 0:
        st.write(f"**Calculated grant per modelled additional outcome: COP "
                 f"{leading['grant_cop']/leading['modeled_additional_work']:,.0f}.** "
                 'This divides the illustrative grant by the scenario gain; it is not measured cost-effectiveness or financial return.')
    else:
        st.write('No affordable alternative adds positive paid-work outcomes under these assumptions. '
                 'The employment-only rule retains current activity and leaves the additional grant unallocated.')
    st.write('**Assumptions used:** ' + HYPOTHESES[cfg['hypothesis']]['label'] +
             f" · {cfg['missing_case']} missing-follow-up case · {cfg['cost_case']} costs.")
    st.caption('Change the explanation in section 3 to recalculate this result, or change the available grant above.')

    st.subheader('1 · Start with what people report')
    st.write('A listening report names ASITAPUR, ACAMCOPAZ and ECOSOSTENIBLE when describing how domestic '
             'work and care responsibilities limit women’s participation in training. A separate account raises '
             'capital, sales and access constraints. These accounts motivate different responses.')
    with st.expander('Read the documentary evidence'):
        evidence = load_evidence()
        row = evidence[evidence.claim_id.eq('batch_03_p24-35:75')].iloc[0]
        st.markdown('> ' + ' '.join(row.source_sentence.split()))
        st.caption(f"{row.source_pdf} · PDF page {int(row.source_page) + 1}. "
                   'The named associations are documented mentions, not confirmed care providers. '
                   'The contrasting individual account is not linked to these same women.')

    st.subheader('2 · Compare three funding choices')
    details = {'O0': 'Keep existing activity and funding in place. No new support package.',
               'O1': 'Additional coordination, local transport, access sessions and administration. The COP 10M covers this shared support bundle, not transport alone.',
               'O2': 'Everything in the timing/transport bundle, plus a care/access allowance. This is an alternative to O1, not a second package to add to its cost.'}
    for col, option in zip(st.columns(3), ['O0', 'O1', 'O2']):
        with col, st.container(border=True):
            st.markdown('**' + titles[option] + '**')
            st.metric('Additional funding', f"COP {by_id[option]['grant_cop']/1e6:g}M")
            st.write(details[option])
            st.metric('Additional paid-work outcomes / 60', f"{by_id[option]['modeled_additional_work']:.2f}")
    st.caption('Funding is additional to existing programme expenditure. Employment figures are scenario differences '
               'versus continuing current activity, at 12 months, per 60 hypothetical assigned participants. '
               'Zero means no additional change, not no existing employment. Fractions are calculated counts.')

    st.subheader('3 · Change the explanation. Does the funding case still hold?')
    st.session_state.setdefault('care_demo_explanation', cfg['hypothesis'])
    st.radio('Which explanation should we explore?', list(HYPOTHESES),
             format_func=lambda k: {'care': 'Care is the main access barrier',
                                   'coordination': 'Timing and transport are enough',
                                   'market': 'Market and capital constraints limit paid work'}[k],
             key='care_demo_explanation', on_change=apply_explanation)
    # Radio changes update the shared config before the next run, including cards above.
    st.write('**Active explanation:** ' + HYPOTHESES[cfg['hypothesis']]['label'])
    delta_cost = by_id['O2']['grant_cop'] - by_id['O1']['grant_cop']
    delta_work = by_id['O2']['modeled_additional_work'] - by_id['O1']['modeled_additional_work']
    st.markdown(f"**Adding care requires COP {delta_cost/1e6:g}M more and changes the scenario by "
                f"{delta_work:+.2f} paid-work outcomes per 60 compared with timing/transport support.**")
    messages = {
        'care': 'If care is the binding barrier, the assumed extra benefit gives a reason to develop and test the combined offer. Confirm care preferences, delivery capacity and full costs first.',
        'coordination': 'If timing and transport are sufficient, both support options have the same assumed employment benefit. The additional care allowance has no employment justification in this scenario.',
        'market': 'If market and capital constraints prevent employment gains, neither access package adds paid work in this scenario. Investigate the constraint and consider other responses before expanding access funding.'}
    st.success(messages[cfg['hypothesis']])
    st.caption('Selecting an explanation changes explicit assumptions; it does not establish that the explanation is true. '
               'The model does not assign probabilities to these explanations.')
    with st.expander('How are the prices and employment numbers calculated?'):
        from app_pages.care_presentation import render_calculation_trace
        render_calculation_trace(cfg)
    with st.expander('Compare every explanation side by side'):
        data = []
        for key, h in HYPOTHESES.items():
            alternatives, _ = option_results(dict(cfg, hypothesis=key))
            for r in alternatives:
                data.append({'Explanation': h['label'], 'Choice': titles[r['option']],
                             'Additional funding (COP M)': r['grant_cop']/1e6,
                             'Additional paid work / 60': r['modeled_additional_work']})
        st.dataframe(pd.DataFrame(data).round(2), hide_index=True, width='stretch')

    st.subheader('4 · Turn the comparison into a reviewable next step')
    st.write('Before funding delivery, identify the existing programme, ask women who attend and those who cannot, '
             'specify the care offer, and obtain provider prices. Track participation and paid work separately.')
    st.write('**Evidence that would change this choice:** ' + HYPOTHESES[cfg['hypothesis']]['test'])
    choice = st.selectbox('Response to develop next', ['O0', 'O1', 'O2'], format_func=lambda k: titles[k],
                          index=2, key='care_demo_choice')
    rationale = st.text_area('Reasoning and unresolved questions', key='care_demo_rationale',
                             placeholder='Record why this response merits further development and what remains uncertain.')
    draft = {'status': 'demonstration_discussion_draft', 'basis': 'synthetic', 'config': cfg,
             'calculated_result': {'rule': 'maximum_employment_then_lowest_grant', 'budget_cop': budget * 1e6,
                                   'leading_option': leading['option'], 'result': leading},
             'selected_response': choice, 'comparison': rows, 'rationale': rationale,
             'review_question': HYPOTHESES[cfg['hypothesis']]['test'],
             'commitment': 'No funding approval or delivery commitment'}
    st.download_button('Download discussion brief', json.dumps(draft, indent=2), 'care_discussion_brief.json', 'application/json')
    st.caption('For source-linked costing, parameter review, the ecosystem graph and saved decision records, '
               'switch to Full working case at the top of this page.')


def render_demo():
    from app_pages.care_interactive import render_interactive_demo
    render_interactive_demo()
