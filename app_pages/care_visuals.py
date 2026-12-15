"""Plotly views of existing care and integrated allocation calculations."""
import textwrap

import plotly.graph_objects as go

GREEN = '#248776'
ORANGE = '#dc617b'
BLUE = '#437FA0'
GRAY = '#ADB7B2'
PURPLE = '#8B638A'
LABELS = {'O0': 'Continue activity', 'O1': 'Timing / transport', 'O2': 'Shared support + care'}
EXPLANATIONS = {'care': 'Care is binding', 'coordination': 'Timing / transport', 'market': 'Market constraints'}


def style(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=20, r=25, t=35, b=35),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      font=dict(size=13), legend=dict(orientation='h', y=-.18),
                      transition=dict(duration=350))
    return fig


def care_network(hypothesis, rows, budget, selected):
    positions, nodes = {}, {}
    barriers = {'care': 'Care duties', 'coordination': 'Practical access', 'market': 'Markets / capital'}
    for i, key in enumerate(barriers):
        y = 2-i
        nodes['e:'+key] = ('Reported context', barriers[key], ORANGE)
        nodes['h:'+key] = ('Working explanation', EXPLANATIONS[key], GREEN)
        positions['e:'+key], positions['h:'+key] = (0,y), (1,y)
    for i, row in enumerate(rows):
        key = row['option']
        nodes[key] = ('Proposed response', LABELS[key], BLUE)
        positions[key] = (2, 2-i)
    for i, (key, label) in enumerate([('participation','Participation'), ('work','Paid work'), ('fairness','Fairness')]):
        nodes[key] = ('Modelled outcome', label, PURPLE)
        positions[key] = (3, 2-i)
    fig = go.Figure()
    for key in barriers:
        a,b=positions['e:'+key],positions['h:'+key]
        fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode='lines',
            line=dict(color=GREEN if key==hypothesis else GRAY,width=3 if key==hypothesis else 1,dash='solid'),
            text=['Reported context motivates interpretation']*2,hoverinfo='text',showlegend=False))
        for option in ['O1','O2']:
            a,b=positions['h:'+key],positions[option]
            fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode='lines',
                line=dict(color=GREEN if key==hypothesis else '#D8DEDA',width=2 if key==hypothesis else 1,dash='dot'),
                text=['Assumed response under this explanation']*2,hoverinfo='text',showlegend=False))
    for option in ['O1','O2']:
        for outcome in ['participation','work','fairness']:
            a,b=positions[option],positions[outcome]
            fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode='lines',
                line=dict(color=BLUE if option==selected else '#D8DEDA',width=2 if option==selected else 1,dash='dot'),
                text=['Synthetic scenario calculation; employment and trajectories are separate modules']*2,hoverinfo='text',showlegend=False))
    rows_by_id={r['option']:r for r in rows}
    for key,(kind,label,color) in nodes.items():
        active = key == 'h:'+hypothesis or key == selected
        affordable = key not in rows_by_id or rows_by_id[key]['grant_cop'] <= budget*1e6
        desc = label
        if key in rows_by_id:
            r=rows_by_id[key]
            desc+=f"<br>COP {r['grant_cop']/1e6:g}M · {r['modeled_additional_work']:.2f} additional outcomes"
            if not affordable:desc+='<br>Above current grant ceiling'
        fig.add_trace(go.Scatter(x=[positions[key][0]], y=[positions[key][1]],mode='markers+text',
            text=['<br>'.join(textwrap.wrap(label,19))],textposition='top center',customdata=[key],
            hovertext=[desc],hovertemplate='%{hovertext}<extra>'+kind+'</extra>',showlegend=False,
            marker=dict(size=28 if active else 19,color=color if affordable else '#D5D9D6',
                        line=dict(color=GREEN if active else 'white',width=4 if active else 1))))
    for x,title in enumerate(['Reported context','Explanations','Funding responses','Outcomes']):
        fig.add_annotation(x=x,y=2.65,text=title,showarrow=False,font=dict(size=12,color='#65716A'))
    style(fig,440)
    fig.update_layout(xaxis=dict(visible=False,range=[-.45,3.45],fixedrange=True),
                      yaxis=dict(visible=False,range=[-.45,2.9],fixedrange=True),clickmode='event+select',dragmode=False)
    return fig, nodes


def cost_bars(cash, scale):
    fig=go.Figure()
    for row in cash.itertuples():
        care=row.description=='Care and access support'
        value=row.amount_base_cop*scale/1e6
        fig.add_trace(go.Bar(name=row.description,y=[LABELS['O1'],LABELS['O2']],
                            x=[0 if care else value,value],orientation='h',
                            hovertemplate='%{fullData.name}<br>COP %{x:.2f}M<extra></extra>'))
    style(fig,310)
    fig.update_layout(barmode='stack',xaxis_title='Additional grant (COP millions)',yaxis=dict(autorange='reversed'))
    return fig


def outcome_dots(rows, budget, previous=None):
    fig=go.Figure()
    for r in rows:
        label=LABELS[r['option']]
        fig.add_trace(go.Scatter(x=[r['work_low'],r['work_high']],y=[label,label],mode='lines',
            line=dict(width=6,color='#CCD8D0'),showlegend=False,
            hovertemplate='Missing-outcome sensitivity: %{x:.2f}<extra></extra>'))
    if previous:
        fig.add_trace(go.Scatter(x=[r['modeled_additional_work'] for r in previous],
            y=[LABELS[r['option']] for r in previous],mode='markers',name='Previous comparison',
            marker=dict(size=14,color=GRAY,symbol='circle-open'),hovertemplate='Previous: %{x:.2f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=[r['modeled_additional_work'] for r in rows],y=[LABELS[r['option']] for r in rows],
        mode='markers+text',text=[f"{r['modeled_additional_work']:.2f}" for r in rows],textposition='top center',
        marker=dict(size=15,color=[GREEN if r['grant_cop']<=budget*1e6 else GRAY for r in rows]),
        name='Current comparison',hovertemplate='%{y}<br>%{x:.2f} additional outcomes<extra></extra>'))
    fig.add_vline(x=0,line_dash='dot',line_color=GRAY)
    style(fig,310)
    fig.update_layout(xaxis_title='Additional paid work per 60 at 12 months',yaxis=dict(autorange='reversed'))
    return fig


def trajectory_plot(trajectories, option, field):
    fig=go.Figure()
    selected=trajectories[trajectories.option.eq(option)]
    for (perspective,arm),group in selected.groupby(['perspective','arm']):
        fig.add_trace(go.Scatter(x=group.quarter,y=100*group[field],mode='lines+markers',
            name=perspective.replace('Perspective ','Group ')+' · '+arm,
            line=dict(color=BLUE if perspective.endswith('A') else ORANGE,dash='solid' if arm=='Decision' else 'dash'),
            hovertemplate='Quarter %{x}<br>%{y:.1f}%<extra>%{fullData.name}</extra>'))
    style(fig,310)
    fig.update_layout(xaxis=dict(title='Quarter after start',dtick=1),yaxis=dict(title='Synthetic scale (%)',range=[0,100]))
    return fig


def allocation_network(fixture, result, highlight_changes=False):
    before=set(result['prior_portfolios'][0]['package_ids'])
    after=set(result['posterior_portfolios'][0]['package_ids'])
    fig=go.Figure()
    pos={'A':(0,2),'B':(0,1),'C':(0,0),'T':(1.5,2.3),'TC':(1.5,1.65),'E':(1.5,.8),'M':(1.5,-.05)}
    for package in fixture['packages']:
        key=package['id']; a,b=pos[package['cohort_id']],pos[key]
        fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode='lines',showlegend=False,
                                line=dict(color=GREEN if key in after else GRAY,width=3 if key in after else 1),hoverinfo='skip'))
    for key in ['A','B','C']:
        fig.add_trace(go.Scatter(x=[pos[key][0]],y=[pos[key][1]],mode='markers+text',text=[f'Cohort {key}<br>60 people'],
             textposition='middle left',customdata=['cohort:'+key],marker=dict(size=32,color=BLUE),showlegend=False))
    for package in fixture['packages']:
        key=package['id']; changed=(key in before)!=(key in after)
        name={'T':'Training + access','TC':'Training + access + care','E':'Enterprise support','M':'Market linkage'}[key]
        status='Funded after update' if key in after else 'Funded before only' if key in before else 'Unfunded'
        fig.add_trace(go.Scatter(x=[pos[key][0]],y=[pos[key][1]],mode='markers+text',text=[name],textposition='middle right',
             customdata=[key],hovertext=[status],hovertemplate='%{text}<br>%{hovertext}<extra></extra>',showlegend=False,
             marker=dict(size=30 if key in after else 22,color=GREEN if key in after else ORANGE if key in before else GRAY,
                         opacity=1 if not highlight_changes or changed else .3,
                         line=dict(width=4 if changed else 1,color=ORANGE if changed else 'white'))))
    style(fig,370)
    fig.update_layout(xaxis=dict(visible=False,range=[-.8,3.8],fixedrange=True),
                      yaxis=dict(visible=False,range=[-.5,2.7],fixedrange=True),dragmode=False,clickmode='event+select')
    return fig
