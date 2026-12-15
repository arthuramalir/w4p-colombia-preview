"""Hierarchical idea graph and linked model-view inspector for the care page."""
import textwrap
import plotly.graph_objects as go
import streamlit as st
from semantic_pipeline.care_bridge import build_care_bridge


def render_care_idea_graph(config):
    bridge = build_care_bridge(config)
    nodes = {n['id']: n for n in bridge['nodes']}
    st.subheader('1 · Explore how the problem is understood')
    depth = st.select_slider('Graph detail', ['Issues & perspectives', 'Mechanisms & options', 'Claims & model views', 'Sources'],
                             value='Mechanisms & options', key='care_graph_depth')
    levels = {'issue': 0, 'perspective': 1, 'mechanism': 2, 'option': 2, 'claim': 3, 'model_view': 3, 'source': 4}
    cutoff = ['Issues & perspectives', 'Mechanisms & options', 'Claims & model views', 'Sources'].index(depth) + 1
    shown = [n for n in nodes.values() if levels[n['kind']] <= cutoff]
    positions = {}
    for level in range(5):
        group = [n for n in shown if levels[n['kind']] == level]
        for i, node in enumerate(group):
            positions[node['id']] = (i - (len(group) - 1) / 2, -level)
    fig = go.Figure()
    for relation in sorted({e['relation'] for e in bridge['links']}):
        x, y = [], []
        for edge in bridge['links']:
            if edge['relation'] == relation and edge['source'] in positions and edge['target'] in positions:
                a, b = positions[edge['source']], positions[edge['target']]
                x.extend([a[0], b[0], None]); y.extend([a[1], b[1], None])
        fig.add_trace(go.Scatter(x=x, y=y, mode='lines', name=relation.replace('_', ' '),
                                line=dict(color='#c5cec5', width=1), hoverinfo='name', showlegend=False))
    colors = {'issue': '#b16b40', 'perspective': '#4e6e58', 'mechanism': '#477b9a',
              'option': '#957343', 'claim': '#7b8e79', 'model_view': '#906582', 'source': '#99978e'}
    sizes = {'issue': 48, 'perspective': 29, 'mechanism': 21, 'option': 21, 'claim': 13, 'model_view': 13, 'source': 9}
    for kind in levels:
        group = [n for n in shown if n['kind'] == kind]
        if not group:
            continue
        fig.add_trace(go.Scatter(x=[positions[n['id']][0] for n in group], y=[positions[n['id']][1] for n in group],
                                mode='markers+text' if levels[kind] <= 2 else 'markers',
                                text=['<br>'.join(textwrap.wrap(n['label'], 27)) for n in group],
                                textposition='top center', customdata=[n['id'] for n in group],
                                name=kind.replace('_', ' ').capitalize(), hovertemplate='%{text}<extra>%{fullData.name}</extra>',
                                marker=dict(size=sizes[kind], color=colors[kind], line=dict(width=1, color='white'))))
    fig.update_layout(height=570, margin=dict(l=30, r=30, t=75, b=25),
                      xaxis=dict(visible=False), yaxis=dict(visible=False), legend=dict(orientation='h'),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    event = st.plotly_chart(fig, key='care_idea_network', on_select='rerun', selection_mode='points',
                            width='stretch', alt='Care issue hierarchy linking perspectives to mechanisms, claims, options and numerical model views')
    st.caption('Large nodes are broad issues. Smaller nodes open their interpretations, evidence and assumptions. '
               'Click a node or choose it below. Node size encodes hierarchy level.')
    ids = [n['id'] for n in shown]
    points = event.selection.points
    picked = points[-1].get('customdata') if points else None
    if picked in ids and picked != st.session_state.get('care_graph_consumed'):
        st.session_state['care_graph_inspect'] = picked
    st.session_state['care_graph_consumed'] = picked
    if st.session_state.get('care_graph_inspect') not in ids:
        st.session_state['care_graph_inspect'] = ids[0]
    selected = st.selectbox('Inspect idea or model input', ids, key='care_graph_inspect',
                            format_func=lambda key: nodes[key]['kind'].replace('_', ' ') + ' · ' + nodes[key]['label'])
    entry = nodes[selected]
    st.markdown('**' + entry['label'] + '**')
    for field in ('interpretation_en', 'limits_en', 'feedback_question'):
        if entry.get(field):
            st.write(entry[field])
    hypothesis = selected.split(':')[1] if entry['kind'] in ('issue', 'perspective', 'mechanism', 'model_view') else None
    if hypothesis in ('care', 'coordination', 'market'):
        def apply_mechanism():
            st.session_state['care_hypothesis'] = hypothesis
            st.session_state['care_config'] = dict(config, hypothesis=hypothesis)
            st.session_state['care_applied_node'] = selected
        st.button('Use this explanation in the comparison', key='care_apply_explanation',
                   on_click=apply_mechanism, type='primary')
        st.caption('Browsing the graph leaves the active comparison settings in place. Apply an explanation explicitly to change them.')
    with st.expander('Evidence and model-view details'):
        st.json(entry)
    linked = [e for e in bridge['links'] if selected in (e['source'], e['target'])]
    for edge in linked:
        st.caption(nodes[edge['source']]['label'] + ' → ' + edge['relation'].replace('_', ' ') + ' → ' + nodes[edge['target']]['label'])
    return bridge
