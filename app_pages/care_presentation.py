"""Presentation summary of the active mechanism and competing model results."""
import pandas as pd
import streamlit as st
from semantic_pipeline.care_comparison import compare_mechanisms


def render_calculation_trace(config):
    from app_pages.care_example_model import PILOT, load_budget, scenario_result
    from app_pages.care_governance import HYPOTHESES, option_results

    package, cash = load_budget()
    scale = float(package[f"cost_{config['cost_case'].lower()}_cop"]) / float(package.cost_base_cop)
    rows, _ = option_results(config)
    by_id = {r['option']: r for r in rows}
    with st.container(border=True):
        st.subheader('What are we buying, and where do the work numbers come from?')
        st.warning('All amounts, pilot counts and multipliers here are invented for this example. '
                   'The calculations are reproducible; the inputs are not measured programme results.')
        st.markdown('**O0 · Continue current activity:** no additional package expenditure. '
                    'Existing training, spending and paid work continue. Zero means zero incremental change.\n\n'
                    '**O1 · Timing, coordination & transport:** a shared support package, not transport alone.\n\n'
                    '**O2 · O1 plus a care/access allowance:** the same shared package plus one extra allowance. '
                    'The care service, eligible users, hours and provider price have not been specified.')
        costs = pd.DataFrame({
            'Budget item': cash.description,
            'Base O1 (COP M)': cash.amount_base_cop.where(~cash.description.eq('Care and access support'), 0) / 1e6,
            'Base O2 (COP M)': cash.amount_base_cop / 1e6,
        })
        costs.loc['total'] = ['TOTAL', costs['Base O1 (COP M)'].sum(), costs['Base O2 (COP M)'].sum()]
        st.dataframe(costs.reset_index(drop=True).round(6), hide_index=True, width='stretch')
        st.write(f"**Selected {config['cost_case']} cost case:** base lines × {scale:.4f}. "
                 f"O1 = COP {by_id['O1']['grant_cop']/1e6:g}M; O2 = COP {by_id['O2']['grant_cop']/1e6:g}M; "
                 f"extra allowance = COP {(by_id['O2']['grant_cop']-by_id['O1']['grant_cop'])/1e6:g}M.")
        st.caption('These are package-level planning allowances, not prices per woman or per care session. '
                   'Full training, evaluation and a specified care service are not fully costed. '
                   'Partner space (COP 1.2M in-kind at base) is outside the cash total; participant time is unpriced.')
        st.markdown('**Step 1 · Invented employment reference: two groups of 60 women**')
        st.dataframe(PILOT[['Arm', 'Assigned', '12-month follow-ups', 'In paid work']], hide_index=True, width='stretch')
        baseline = scenario_result(config['missing_case'], by_id['O2']['grant_cop'])
        u, s = PILOT.iloc[0], PILOT.iloc[1]
        um = int(u.Assigned - u['12-month follow-ups'])
        sm = int(s.Assigned - s['12-month follow-ups'])
        uw = float(u['In paid work']) + um * baseline['usual_missing_rate']
        sw = float(s['In paid work']) + sm * baseline['support_missing_rate']
        st.write(f"Selected missing-follow-up assumption: **{config['missing_case']}**. "
                 f"Usual activity has {um} missing outcomes; combined support has {sm}.")
        st.code(f"Usual activity: 16 + {um} × {baseline['usual_missing_rate']:.6f} = {uw:.2f}\n"
                f"Combined support: 23 + {sm} × {baseline['support_missing_rate']:.6f} = {sw:.2f}\n"
                f"Reference contrast per 60 assigned: {sw:.2f} − {uw:.2f} = {baseline['additional_work']:.2f}", language='text')
        st.caption('Central imputes each group’s observed work rate to its missing participants: 16/48 and 23/50. '
                   'Cautious assigns all missing usual-activity outcomes to paid work and all missing support outcomes '
                   'to no paid work; Favourable reverses this. The resulting reference contrasts are −5, 7.6 and 17. '
                   'There is no separate transport-only pilot. Fractions are modelled counts, not fractional observed people.')
        st.markdown('**Step 2 · Apply the selected explanation’s assumed multipliers**')
        h = HYPOTHESES[config['hypothesis']]
        st.write(h['label'])
        for option in ['O0', 'O1', 'O2']:
            row = by_id[option]
            st.write(f"{option}: {baseline['additional_work']:.2f} × {row['employment_multiplier']:.2f} "
                     f"= **{row['modeled_additional_work']:.2f} additional paid-work outcomes per 60**, relative to O0.")
        extra = by_id['O2']['modeled_additional_work'] - by_id['O1']['modeled_additional_work']
        st.write(f"**O2 minus O1 in this scenario: {extra:+.2f} additional outcomes per 60.** "
                 'This difference is imposed by the multipliers; it is not an identified effect of care.')
        st.caption('Care explanation: O1 ×0.30, O2 ×1.00. Coordination explanation: both ×0.80. '
                   'Market explanation: both ×0.00. These factors are owner-set assumptions, not NLP estimates or probabilities. '
                   'Changing costs does not change employment. Participation/fairness sliders affect a separate toy model; '
                   'their trajectories do not generate these employment counts. Missing-outcome ranges are sensitivity bounds, '
                   'not confidence intervals, and zero under the market explanation is an assumption of zero benefit, not certainty.')


def render_comparison(config):
    from app_pages.care_governance import HYPOTHESES, OPTIONS, option_parameters
    from app_pages.care_planning import render_source_planning
    render_source_planning()
    st.subheader('Synthetic sensitivity example · Competing explanations')
    h = HYPOTHESES[config['hypothesis']]
    st.info('Active explanation · ' + h['label'])
    with st.expander('Legacy invented pilot and budget: inspect all calculations'):
        render_calculation_trace(config)
    comparison = compare_mechanisms(config)
    data = []
    for case in comparison['comparisons']:
        for row in case['options']:
            data.append({'Explanation': case['label'], 'Response': row['name'],
                         'Grant (COP M)': row['grant_cop'] / 1e6,
                         'Additional paid work / 60': row['modeled_additional_work'],
                         'Participation A (pp)': row['participation_a_pp'],
                         'Participation B (pp)': row['participation_b_pp'] if 'participation_b_pp' in row else None,
                         'Fairness A (pp)': row['fairness_a_pp'], 'Fairness B (pp)': row['fairness_b_pp']})
    st.caption('All explanations use the same delivery, cost and missing-follow-up settings. '
               'Only their access increments and employment multipliers change. Results are synthetic scenarios.')
    st.dataframe(pd.DataFrame(data).dropna(axis=1, how='all').round(2), hide_index=True, width='stretch',
                 alt='Nine response scenarios compared under care, coordination and market explanations')
    st.markdown('**How to read the comparison**')
    st.write('Care assumes the combined offer adds more paid-work benefit. Coordination assumes the two support offers '
             'produce the same paid-work benefit, with different costs. Market constraints assume access can improve '
             'while additional paid work stays at zero. Compare participation and fairness alongside cost and work.')
    with st.expander('Active numerical assumptions and their rationale'):
        for option, label in OPTIONS.items():
            params = option_parameters(config, option)
            st.markdown('**' + label + '**')
            st.write(f"Access increment {params['access']:.2f} · employment multiplier {h['work_multiplier'][option]:.2f}")
        st.write(h['evidence'])
        st.caption(h['challenge'])
        st.json(comparison['shared_settings'], expanded=False)
    st.markdown('**What would make us reconsider?**')
    st.write(h['test'])
    st.caption('3 · Use Compare options to adjust shared assumptions, then Decision record to save a response and its reasoning.')
