"""Clickable projection of Hyperbase nesting, using the Mapping Plotly stack."""
import textwrap
import networkx as nx
import plotly.graph_objects as go
import streamlit as st


def render_graph(perspective, registry):
    from hyperbase import hedge
    graph = nx.DiGraph()

    def visit(edge, path):
        token = str(edge)
        node = 'node_' + path
        if token in registry or token.split('/')[0] in registry:
            entry = registry.get(token, registry.get(token.split('/')[0]))
            value = entry['value']
            label = value if isinstance(value, str) else str(value)
            kind = entry['kind']
        elif token.startswith('('):
            label = str(edge[0]).split('/')[0].replace('_', ' ')
            kind = 'relation'
        else:
            label, kind = token, 'atom'
        graph.add_node(node, label=label, kind=kind, expression=token)
        if token.startswith('('):
            for i, child in enumerate(edge[1:]):
                child_id = visit(child, path + '_' + str(i))
                graph.add_edge(node, child_id)
        return node

    visit(hedge(perspective['hyperedge']), '0')
    positions = nx.spring_layout(graph, seed=42, iterations=65)
    x, y = [], []
    for a, b in graph.edges:
        x.extend([positions[a][0], positions[b][0], None])
        y.extend([positions[a][1], positions[b][1], None])
    fig = go.Figure(go.Scatter(x=x, y=y, mode='lines', hoverinfo='skip',
                              line={'color': '#c6cec7', 'width': 1}, showlegend=False))
    colors = {'relation': '#4e6e58', 'source': '#a46e36', 'reading': '#467c9d',
              'feedback_question': '#945b82', 'framing_family': '#bb5a38'}
    for kind in sorted({v['kind'] for _, v in graph.nodes(data=True)}):
        ids = [n for n, v in graph.nodes(data=True) if v['kind'] == kind]
        fig.add_trace(go.Scatter(
            x=[positions[n][0] for n in ids], y=[positions[n][1] for n in ids],
            mode='markers', name=kind.replace('_', ' ').capitalize(), customdata=ids,
            text=['<br>'.join(textwrap.wrap(graph.nodes[n]['label'], 65)) for n in ids],
            hovertemplate='%{text}<extra>%{fullData.name}</extra>',
            marker={'size': 14 if kind == 'relation' else 10, 'color': colors.get(kind, '#87968c')}))
    fig.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0),
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      legend=dict(orientation='h'))
    event = st.plotly_chart(fig, width='stretch', on_select='rerun', selection_mode='points',
                            key='nested_network_' + perspective['id'],
                            alt='Perspective composition graph with claims, qualifications, sources and feedback questions')
    st.caption('Click a node to inspect it. Lines show containment from a relation to its arguments. '
               'Colours distinguish semantic roles. Position is a layout choice.')
    points = event.selection.points
    if points:
        picked = points[-1].get('customdata')
        if picked in graph:
            entry = graph.nodes[picked]
            st.markdown('**' + entry['kind'].replace('_', ' ').capitalize() + '**')
            st.write(entry['label'])
            with st.expander('Stored Hyperbase expression'):
                st.code(entry['expression'], language=None, wrap_lines=True)
