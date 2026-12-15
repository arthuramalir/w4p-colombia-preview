"""Interactive presentation workspace over existing, separate model contracts."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app_pages.care_governance import DEFAULT_CONFIG, HYPOTHESES, option_results
from app_pages.care_example_model import load_evidence, load_budget
from app_pages.care_visuals import (GREEN, ORANGE, BLUE, GRAY, LABELS, care_network, cost_bars,
                                    outcome_dots, trajectory_plot, allocation_network, style)

ROOT=Path(__file__).resolve().parents[1]


def render_care():
    from app_pages.care_demo import apply_explanation, reset_demo
    st.session_state.setdefault('care_demo_explanation', st.session_state.get('care_hypothesis','care'))
    with st.container(border=True):
        left,right=st.columns([2,1])
        with left:
            st.radio('Which explanation should we explore?', list(HYPOTHESES),
                     format_func=lambda k: {'care':'Care is the main access barrier','coordination':'Timing and transport are enough',
                                           'market':'Market and capital constraints limit paid work'}[k],
                     key='care_demo_explanation',on_change=apply_explanation)
        with right:
            budget=st.slider('Additional grant available (COP M)',0.,30.,14.,.5,key='care_demo_budget')
            st.button('Reset demonstration',on_click=reset_demo)
        with st.expander('Missing follow-up, prices and delivery assumptions'):
            a,b,c=st.columns(3)
            a.selectbox('Missing work outcomes',['Cautious','Central','Favourable'],key='care_missing_case')
            b.selectbox('Planning cost case',['Low','Base','High'],key='care_cost_case')
            c.slider('Share of access improvement delivered',0.,1.,step=.05,key='care_delivery')
            st.caption('Delivery changes participation and fairness only. Employment changes with explanation and missing follow-up. '
                       'Costs change with the planning cost case.')
    cfg={k:st.session_state.get('care_'+k,v) for k,v in DEFAULT_CONFIG.items()}
    rows,trajectories=option_results(cfg)
    leading=sorted([r for r in rows if r['grant_cop']<=budget*1e6],key=lambda r:(-r['modeled_additional_work'],r['grant_cop']))[0]
    by_id={r['option']:r for r in rows}
    st.success('Result under the active assumptions: '+{'O0':'Continue current activity','O1':'Improve timing & transport','O2':'Add care to the same support'}[leading['option']])
    a,b,c=st.columns(3)
    a.metric('Funding used',f"COP {leading['grant_cop']/1e6:g}M")
    b.metric('Additional paid-work outcomes / 60',f"{leading['modeled_additional_work']:.2f}")
    c.metric('Unallocated grant',f"COP {budget-leading['grant_cop']/1e6:g}M")
    st.caption('Employment-only rule: largest affordable scenario gain, then smaller grant. O1 and O2 are mutually '
               'exclusive alternatives. Existing activity continues under O0. Additional outcomes cover 12 months.')

    st.subheader('Explore the evidence and decision graph')
    fig,nodes=care_network(cfg['hypothesis'],rows,budget,leading['option'])
    event=st.plotly_chart(fig,key='care_demo_graph',on_select='rerun',selection_mode='points',width='stretch',
                          alt='Reported barriers, working explanations, funding responses and separately modelled outcomes')
    st.caption('Solid links: context informs interpretation. Dotted links: assumed mechanisms or model calculations. '
               'Green outline: active explanation or selected funding response. Grey response: unaffordable. '
               'Click a node to inspect; browsing does not change the explanation.')
    points=event.selection.points
    picked=points[-1].get('customdata') if points else None
    if picked in nodes and picked!=st.session_state.get('care_demo_consumed'):
        st.session_state['care_demo_inspect']=picked
    st.session_state['care_demo_consumed']=picked
    st.session_state.setdefault('care_demo_inspect','e:care')
    selected=st.selectbox('Inspect a node',list(nodes),format_func=lambda k:nodes[k][0]+' · '+nodes[k][1],key='care_demo_inspect')
    with st.container(border=True):
        if selected.startswith(('e:','h:')):
            hypothesis=selected.split(':')[1]
            h=HYPOTHESES[hypothesis]
            st.write('**'+h['label']+'**')
            st.write(h['evidence'])
            st.caption(h['challenge'])
            st.write('**Review question:** '+h['test'])
            def apply_node():
                st.session_state['care_demo_explanation']=hypothesis
                st.session_state['care_hypothesis']=hypothesis
            st.button('Explore this explanation',on_click=apply_node,key='care_demo_apply',type='primary')
            with st.expander('Read documentary context'):
                evidence=load_evidence()
                row=evidence[evidence.claim_id.eq('batch_03_p24-35:75')].iloc[0]
                st.markdown('> '+' '.join(row.source_sentence.split()))
                st.caption(f"{row.source_pdf} · PDF page {int(row.source_page)+1}. This passage supports the care barrier context.")
                st.caption('barrier context. Timing/transport and market alternatives remain hypotheses; account #15 '
                           'is undated and is not linked to the women in this passage. Named associations are not confirmed providers.')
        elif selected in by_id:
            r=by_id[selected]
            st.write(f"**{LABELS[selected]} · COP {r['grant_cop']/1e6:g}M**")
            st.write({'O0':'Continue existing activities with no additional allocation.',
                      'O1':'Coordination, local transport, access sessions and administration. Transport is only one cost line.',
                      'O2':'The same O1 support plus a care/access allowance. The care service and full training/evaluation costs still need specification.'}[selected])
            st.caption('This is a proposed adaptation around existing activities, not a confirmed programme funding request.')
        else:
            st.write('**'+nodes[selected][1]+'**')
            st.write('Employment uses the invented pilot contrast multiplied by the active explanation’s factor. '
                     'Participation and fairness use a separate deterministic feedback simulation. '
                     'The trajectories do not generate the paid-work count.')

    # A previous comparison is a reference, not another observation or posterior.
    signature=json.dumps(cfg,sort_keys=True)
    last=st.session_state.get('care_demo_last')
    if last and last['signature']!=signature:
        st.session_state['care_demo_previous']=last['rows']
    st.session_state['care_demo_last']={'signature':signature,'rows':rows}
    previous=st.session_state.get('care_demo_previous')
    st.subheader('What the funding buys and what changes')
    a,b=st.columns(2)
    package,cash=load_budget()
    scale=float(package[f"cost_{cfg['cost_case'].lower()}_cop"])/float(package.cost_base_cop)
    with a:
        st.markdown('**Funding composition**')
        st.plotly_chart(cost_bars(cash,scale),width='stretch',alt='Additional grant composition for shared support and support with care')
        st.caption('Package-level allowances. Care is the extra segment; O2 already includes O1. '
                   'In-kind space and participant time are outside these cash totals. No fully priced provider service is established.')
    with b:
        st.markdown('**Paid work at 12 months**')
        st.plotly_chart(outcome_dots(rows,budget,previous),width='stretch',alt='Scenario outcome dots and missing-follow-up sensitivity ranges')
        st.caption('Thick ranges: missing-outcome sensitivity, not confidence intervals. Hollow dots: previous comparison. '
                   'Grey dots: unaffordable at this grant ceiling. Zero under the market explanation is an assumption.')
    delta_cost=by_id['O2']['grant_cop']-by_id['O1']['grant_cop']
    delta_work=by_id['O2']['modeled_additional_work']-by_id['O1']['modeled_additional_work']
    with st.container(border=True):
        a,b=st.columns(2)
        a.metric('Extra funding to add care',f'COP {delta_cost/1e6:g}M')
        b.metric('Modelled difference: care vs shared support',f'{delta_work:+.2f} / 60')
        st.caption('The difference follows the selected employment multipliers. It is not a measured effect of care.')
        with st.expander('Why these numbers? Inspect the full calculation'):
            from app_pages.care_presentation import render_calculation_trace
            render_calculation_trace(cfg)
    st.subheader('Participation and perceived fairness over time')
    a,b=st.columns(2)
    option=a.selectbox('Response trajectory',['O0','O1','O2'],format_func=lambda k:LABELS[k],index=2,key='care_demo_trajectory')
    field=b.radio('Outcome to inspect',['participation','perceived_fairness'],
                   format_func=lambda k:'Participation' if k=='participation' else 'Perceived fairness',horizontal=True,key='care_demo_field')
    st.plotly_chart(trajectory_plot(trajectories,option,field),width='stretch',alt='Four-quarter synthetic participation or fairness trajectories by group and scenario arm')
    st.caption('Groups A/B are invented perspectives, not demographic categories or extracted participant profiles. '
               'These trajectories are separate from employment. Their scale is synthetic, not a measured survey percentage.')
    st.subheader('Record what to develop and what would change the choice')
    st.write(HYPOTHESES[cfg['hypothesis']]['test'])
    rationale=st.text_area('Reasoning and unresolved questions',key='care_demo_rationale')
    choice=st.selectbox('Response to develop next',['O0','O1','O2'],format_func=lambda k:LABELS[k],index=2,key='care_demo_choice')
    draft={'version':'care_interactive_v1','basis':'synthetic','config':cfg,'budget_cop':budget*1e6,'comparison':rows,
           'calculated_result':leading,'selected_response':choice,'rationale':rationale,
           'review_question':HYPOTHESES[cfg['hypothesis']]['test'],'trajectories':trajectories.to_dict('records'),
           'scope':'legacy care example; independent of ecosystem_allocation_v1'}
    st.download_button('Download care comparison and discussion brief',json.dumps(draft,indent=2),
                       'care_interactive_brief.json','application/json')
    with st.expander('All numerical care results'):
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')


def render_portfolio():
    from financial_layer.integrated_portfolio import load_fixture,run_allocation
    from financial_layer.parameter_register import save_snapshot,digest
    f=load_fixture()
    st.caption('Separate fixture: ecosystem_allocation_v1. Three disjoint cohorts of 60; T and TC serve the same '
               'cohort and cannot both receive funding. Costs here include the fixture’s training/evaluation lines. '
               'These are not the COP 10M/14M care allowances.')
    a,b,c=st.columns(3)
    budget=a.slider('Portfolio grant (COP M)',0.,70.,36.,1.,key='iv_budget')
    q=b.slider('View: incremental care outcomes / 60',-10.,20.,7.,.5,key='iv_q')
    sd=c.slider('View uncertainty SD (outcomes)',.2,10.,1.,.1,key='iv_sd')
    enabled=st.checkbox('Apply the numerical view',value=True,key='iv_enabled')
    r=run_allocation(f,int(round(budget*1e6)),q,sd,enabled)
    before,after=r['prior_portfolios'][0],r['posterior_portfolios'][0]
    names={p['id']:p['name'] for p in f['packages']}
    a,b=st.columns(2)
    for col,label,result in [(a,'Baseline allocation',before),(b,'Updated allocation',after)]:
        with col,st.container(border=True):
            st.markdown('**'+label+'**')
            st.write(' + '.join(names[k] for k in result['package_ids']) or 'Continue current activity')
            st.metric('Expected additional outcomes',f"{result['expected_additional_outcomes']:.2f}")
            st.caption(f"COP {result['grant_cop']/1e6:g}M allocated · {result['participants']} hypothetical people · "
                       f"parameter SD {result['parameter_sd']:.2f}")
    changed=st.toggle('Highlight what changed',value=False,key='iv_changes')
    event=st.plotly_chart(allocation_network(f,r,changed),on_select='rerun',selection_mode='points',key='iv_graph',
                          width='stretch',alt='Cohorts and funding options showing baseline and updated allocations')
    st.caption('Green: funded after update. Orange: baseline funding removed. Grey: unfunded. Orange outline: '
               'funding status changed. Cohort links are fixture-defined eligibility, not observed ecosystem relationships.')
    points=event.selection.points
    picked=points[-1].get('customdata') if points else None
    ids=['T','TC','E','M','cohort:A','cohort:B','cohort:C']
    if picked in ids and picked!=st.session_state.get('iv_consumed'):
        st.session_state['iv_inspect']=picked
    st.session_state['iv_consumed']=picked
    st.session_state.setdefault('iv_inspect','TC')
    selected=st.selectbox('Inspect a portfolio node',ids,format_func=lambda k:names.get(k,k.replace('cohort:','Cohort ')),key='iv_inspect')
    if selected.startswith('cohort:'):
        st.write('60 hypothetical eligible people, outside paid work at baseline. Cohorts are explicitly disjoint. '
                 'T and TC are mutually exclusive variants for cohort A.')
    else:
        p=next(p for p in f['packages'] if p['id']==selected)
        i=f['packages'].index(p)
        st.write(f"**{p['name']}** · Cohort {p['cohort_id']} · Prior {r['package_prior_mean'][i]:.2f} "
                 f"and updated {r['package_posterior_mean'][i]:.2f} expected additional outcomes.")
    st.subheader('Budget allocation and outcome comparison')
    a,b=st.columns(2)
    with a:
        fig=go.Figure()
        from financial_layer.integrated_portfolio import package_costs
        costs=package_costs(f)
        for p in f['packages']:
            fig.add_trace(go.Bar(name=p['id']+' · '+p['name'],y=['Before','After'],
                x=[costs[p['id']]/1e6 if p['id'] in x['package_ids'] else 0 for x in [before,after]],orientation='h'))
        fig.add_trace(go.Bar(name='Unallocated',y=['Before','After'],x=[before['unallocated_cop']/1e6,after['unallocated_cop']/1e6],
                            orientation='h',marker_color='#D8DEDA'))
        style(fig,330);fig.update_layout(barmode='stack',xaxis_title='COP millions',yaxis=dict(autorange='reversed'))
        st.plotly_chart(fig,width='stretch',alt='Stacked allocation of the budget before and after the numerical view')
    with b:
        lookup={tuple(x['package_ids']):x for x in r['posterior_portfolios']}
        fig=go.Figure()
        alternatives=r['prior_portfolios']
        for stage,color in [('Prior',GRAY),('Updated',GREEN)]:
            values=[x['expected_additional_outcomes'] if stage=='Prior' else lookup[tuple(x['package_ids'])]['expected_additional_outcomes'] for x in alternatives]
            fig.add_trace(go.Scatter(x=values,y=[x['portfolio'] for x in alternatives],mode='markers',name=stage,
                                    marker=dict(color=color,size=11),hovertemplate='%{y}: %{x:.2f}<extra>%{fullData.name}</extra>'))
        style(fig,max(330,30*len(alternatives)));fig.update_layout(xaxis_title='Expected additional outcomes at 12 months')
        st.plotly_chart(fig,width='stretch',alt='Every feasible portfolio compared under prior and updated means')
    old_under_new=lookup[tuple(before['package_ids'])]['expected_additional_outcomes']
    st.write(f"**Modelled advantage of reallocating: {after['expected_additional_outcomes']-old_under_new:.2f} outcomes**, "
             'compared with keeping the baseline portfolio under the same updated beliefs.')
    st.subheader('When does the allocation change?')
    fig=go.Figure()
    sweep=r['sensitivity_if_view_applied']
    for portfolio in dict.fromkeys(x['portfolio'] for x in sweep):
        group=[x for x in sweep if x['portfolio']==portfolio]
        fig.add_trace(go.Scatter(x=[x['view_sd'] for x in group],y=[x['expected_additional_outcomes'] for x in group],
             mode='lines+markers',name=portfolio,marker=dict(size=11),hovertemplate='View SD %{x:.2f}<br>Leading outcomes %{y:.2f}<extra>%{fullData.name}</extra>'))
    fig.add_vline(x=sd,line_dash='dot',line_color=ORANGE)
    style(fig,320);fig.update_layout(xaxis_title='View uncertainty SD (smaller = more precise)',yaxis_title='Leading portfolio expected outcomes')
    st.plotly_chart(fig,width='stretch',alt='Leading portfolio across view uncertainty levels; dotted line marks current uncertainty')
    st.caption('Coloured segments show the winning portfolio at sampled uncertainty levels. Each point updates the original '
               'prior independently. The curve explores applying the view even if the current update is disabled. '
               'The view is hypothetical, independent numerical information; it is not inferred from the care passages.')
    if r['out_of_bounds_posterior_means']:
        st.warning('Some updated means exceed cohort bounds. Inspect the Gaussian approximation before interpreting this run.')
    with st.expander('Why this result? All assumptions and numerical results'):
        st.write('The objective maximises expected employment under the grant ceiling and mutual exclusions; '
                 'ties prefer smaller grants. Parameter uncertainty is not a prediction interval or an automatic risk penalty.')
        st.json({'parameters':r['parameter_register'],'packages':f['packages'],'covariance':r['package_posterior_covariance']})
        st.dataframe(pd.DataFrame(r['posterior_portfolios']),hide_index=True,width='stretch')
    rationale=st.text_area('Allocation rationale and next review question',key='iv_rationale')
    payload={k:v for k,v in r.items() if k!='content_sha256'}
    payload['presentation_context']={'inspected_node':selected,'highlight_changes':changed,'rationale':rationale}
    export={**payload,'content_sha256':digest(payload)}
    st.download_button('Download complete Bayesian allocation snapshot',json.dumps(export,indent=2),
                       'interactive_bayesian_allocation.json','application/json')
    if st.button('Save local allocation snapshot',key='iv_save'):
        try:
            path=save_snapshot(export,ROOT/'analysis/governance_cases/bayesian_allocation',prefix='bayesian-allocation')
            st.success('Saved '+path.name)
        except (OSError,ValueError) as exc:
            st.error(str(exc))


def render_interactive_demo():
    st.caption('NECOCLÍ · ECOSYSTEM FUNDING WORKSPACE')
    st.title('Explore what to fund, and why')
    st.caption('Documentary context supports the care question. All prices, numerical effects and group trajectories '
               'in these demonstrations are synthetic. Source fidelity does not establish causal impact.')
    mode=st.segmented_control('Decision workspace',['Care decision','Portfolio allocation'],default='Care decision',key='care_visual_workspace')
    if mode=='Portfolio allocation':
        render_portfolio()
    else:
        render_care()
    st.caption('Full working case remains available at the top for source-linked service costing, parameter reviews '
               'and existing saved decisions. No presentation controls alter source records.')
