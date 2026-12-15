"""Presentation of a complete prior/view/update/allocation calculation."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from financial_layer.integrated_portfolio import load_fixture, package_costs, run_allocation
from financial_layer.parameter_register import save_snapshot

ROOT = Path(__file__).resolve().parents[1]
f = load_fixture()
if not globals().get('PUBLIC_VIEW'):
    st.caption('PORTFOLIO ALLOCATION · VERSIONED SYNTHETIC EXPERIMENT')
st.title('From a new view to a funding allocation')
st.write('Compare a baseline portfolio with the allocation after an uncertain view about care support. '
         'Both calculations use the same funding options, budget and eligibility constraints.')
st.info('All prices, cohorts, outcome priors and views in this fixture are synthetic. '
        'These are calculated model results, not measured programme impact or a financial return forecast.')
st.caption(f"Fixture: {f['fixture_id']} · 12-month horizon · COP · Three disjoint hypothetical cohorts of 60 people")
st.caption('All participants are outside paid work at baseline. T and TC are alternatives for the same cohort; '
           'E and M serve separate cohorts. Continuing current activity is always feasible.')
st.session_state.setdefault("ia_budget", f['budget_cop']/1e6)
st.session_state.setdefault("ia_q", f['view']['mean'])
st.session_state.setdefault("ia_sd", f['view']['sd'])
st.session_state.setdefault("ia_enabled", True)
a, b, c = st.columns(3)
budget = a.number_input('Additional grant budget (COP M)', min_value=0., step=1., key='ia_budget', persist_state='session')
q = b.number_input('View: additional care outcomes / 60', min_value=-60., max_value=60., step=.5, key='ia_q', persist_state='session')
sd = c.number_input('View uncertainty SD (outcomes)', min_value=.1, step=.1, key='ia_sd', persist_state='session')
enabled = st.checkbox('Apply the numerical view', key='ia_enabled', persist_state='session')
r = run_allocation(f, int(round(budget * 1e6)), q, sd, enabled)
prior, updated = r['prior_portfolios'][0], r['posterior_portfolios'][0]
names = {p['id']: p['name'] for p in f['packages']}

st.subheader('The calculated allocation')
left, right = st.columns(2)
for col, title, result in [(left, 'Before the view', prior), (right, 'After the view' if enabled else 'View disabled', updated)]:
    with col, st.container(border=True):
        st.markdown('**' + title + '**')
        st.write(' + '.join(names[k] for k in result['package_ids']) or 'Continue current activity')
        st.caption('Option IDs: ' + result['portfolio'])
        st.metric('Expected additional paid-work outcomes', f"{result['expected_additional_outcomes']:.2f}")
        st.metric('Grant allocated', f"COP {result['grant_cop']/1e6:g}M")
        st.write(f"Unallocated: COP {result['unallocated_cop']/1e6:g}M · Hypothetical participants: {result['participants']}")
        st.caption(f"Parameter uncertainty SD: {result['parameter_sd']:.2f} outcomes. This is not a prediction interval for realised outcomes.")
st.caption('Rule: maximise expected additional paid work within the grant budget; use the smaller grant to break a mean tie. '
           'Uncertainty is displayed separately and is not silently penalised. Other social benefits are outside this objective.')
before_under_updated = next(x for x in r['posterior_portfolios'] if x['package_ids'] == prior['package_ids'])
advantage = updated['expected_additional_outcomes'] - before_under_updated['expected_additional_outcomes']
st.write(f"**Value of reallocating under the updated beliefs: {advantage:.2f} modelled additional outcomes**, "
         'compared with keeping the baseline portfolio under those same updated beliefs.')
st.caption('This comparison holds the beliefs fixed. The difference between the two headline totals can also include '
           'revisions to beliefs, so it should not itself be described as an effect of reallocating.')
if r['out_of_bounds_posterior_means']:
    st.warning('Some posterior means exceed cohort-level bounds: ' + ', '.join(r['out_of_bounds_posterior_means']))

st.subheader('What changed in the beliefs?')
costs = package_costs(f)
package_table = pd.DataFrame([{'Option': p['id'], 'Activity': p['name'], 'Cohort': p['cohort_id'],
                              'Grant (COP M)': costs[p['id']]/1e6, 'Prior outcomes': r['package_prior_mean'][i],
                              'Updated outcomes': r['package_posterior_mean'][i],
                              'Prior SD': np.sqrt(r['package_prior_covariance'][i][i]),
                              'Updated SD': np.sqrt(r['package_posterior_covariance'][i][i])}
                             for i, p in enumerate(f['packages'])])
st.dataframe(package_table.round(3), hide_index=True, width='stretch', alt='Costs and prior/posterior outcomes for four funding options')
st.write('TC = T plus the incremental care effect. The prior care increment is 1 outcome with SD 2. '
         f"The entered view is {q:g} with SD {sd:g}; the resulting care belief is "
         f"{r['underlying_posterior_mean'][1]:.2f} with SD {np.sqrt(r['underlying_posterior_covariance'][1][1]):.2f}.")
st.caption('The view is a hypothetical independent judgment, not a number extracted from the care reports. '
           'No market-equilibrium prior is assumed. Gaussian effects remain unbounded approximations; '
           'posterior covariance is retained rather than adding independent package SDs.')

from app_pages.preview_cases import show_switches
st.subheader('When does uncertainty change the allocation?')
show_switches(r)
sensitivity = pd.DataFrame([{'View SD': x['view_sd'], 'Portfolio': x['portfolio'],
                              'Expected additional outcomes': x['expected_additional_outcomes'],
                              'Grant (COP M)': x['grant_cop']/1e6} for x in r['sensitivity_if_view_applied']])
st.dataframe(sensitivity.round(3), hide_index=True, width='stretch', alt='Allocation sensitivity to uncertainty of the numerical view')
st.caption('Each row independently updates the original prior with the same view mean and a different SD. '
           'Smaller SD means a more precise view. This table explores applying the view even when the checkbox above is disabled.')

with st.expander('Inspect all feasible portfolios, costs and the evidence contract'):
    st.write('Identical feasibility rules before and after updating. T and TC cannot both be selected. '
             'No cross-cohort spillovers or capacity effects are assumed.')
    alternatives = []
    for stage, results in [('Prior', r['prior_portfolios']), ('Posterior', r['posterior_portfolios'])]:
        alternatives.extend({'Stage': stage, **x} for x in results)
    st.dataframe(pd.DataFrame(alternatives), hide_index=True, width='stretch')
    st.markdown('**Quantity × price cost schedule · synthetic nominal COP**')
    st.dataframe(pd.DataFrame(f['cost_lines']), hide_index=True, width='stretch')
    st.markdown('**Registered numerical assumptions**')
    st.json(r['parameter_register'], expanded=False)
    st.markdown('**Package mapping and joint uncertainty**')
    st.json({'packages': f['packages'], 'cohorts': f['cohorts'], 'prior_package_covariance': r['package_prior_covariance'],
             'posterior_package_covariance': r['package_posterior_covariance']}, expanded=False)

st.subheader('Save the complete calculation')
st.download_button('Download inputs, update and portfolio results', json.dumps(r, ensure_ascii=False, indent=2, allow_nan=False),
                   'bayesian_allocation_run.json', 'application/json', key='ia_download')
directory = ROOT / 'analysis' / 'governance_cases' / 'bayesian_allocation'
if not globals().get('PUBLIC_VIEW') and st.button('Save local calculation snapshot', key='ia_save'):
    try:
        path = save_snapshot(r, directory, prefix='bayesian-allocation')
        st.success('Saved local calculation: ' + path.name)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
st.caption('The snapshot includes the complete fixture, input hash, overrides, prior and posterior covariance, '
           'all feasible alternatives, selected portfolios and sensitivity results. Local saving does not authorize funding.')
