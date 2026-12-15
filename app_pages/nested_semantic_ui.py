"""Inspect nested semantic perspectives through the existing Engine room."""
import json
import streamlit as st
from semantic_pipeline.nested import build, scenario


@st.cache_data(max_entries=2)
def graph_snapshot(content):
    return build(json.loads(content)['readings'])


@st.cache_data(max_entries=2)
def corpus_snapshot(stamps):
    from semantic_pipeline.layer import load_layer
    return load_layer()


def render_nested():
    from semantic_pipeline.nested import DATA
    st.header('Nested perspective map')
    st.caption('Hyperbase composition · accepted English working inputs · simulation prototype')
    try:
        scope = st.radio('Semantic coverage', ['Whole corpus', 'Accepted 80-passage development sample'], horizontal=True)
        if scope == 'Whole corpus':
            from semantic_pipeline.layer import ROOT
            paths = ['analysis/embeddings/claims_index.csv', 'analysis/semantic_evidence.csv',
                     'analysis/semantic_evaluation/passages.jsonl', 'semantic_pipeline/data/perspective_readings.json',
                     'redact_names.json']
            graph = corpus_snapshot(tuple((str(p), (ROOT / p).stat().st_mtime_ns if (ROOT / p).exists() else None) for p in paths))
            st.write(graph['coverage'])
        else:
            graph = graph_snapshot((DATA / 'perspective_readings.json').read_text(encoding='utf-8'))
    except ImportError:
        st.error('Install the optional Hyperbase dependency to open the nested map.')
        return
    st.write(graph['generation'])
    choices = {p['id']: p for p in graph['perspectives']}
    options = list(choices)
    default = 0
    if st.query_params.get('nested_perspective') == 'care':
        default = next((i for i, key in enumerate(options)
                        if choices[key]['title_en'] == 'Participation depends on care and practical support'), 0)
    selected = st.selectbox('Perspective', options, index=default,
                            format_func=lambda key: choices[key]['title_en'])
    perspective = choices[selected]
    st.write(perspective['title_en'])
    st.caption(f"{perspective['distinct_source_passages']} source passages")
    from app_pages.nested_graph import render_graph
    if len(perspective['passage_ids']) <= 20:
        render_graph(perspective, graph['registry'])
    else:
        st.info('This topic has many pending statements. Select an accepted perspective or inspect a bounded set below.')
        limit = st.slider('Statements in this graph', 1, min(20, len(perspective['passage_ids'])), 5)
        st.caption('The full selected topic remains in the export. The graph displays the first statements in stable source order.')
        from hyperbase import hedge
        edge = hedge(perspective['hyperedge'])
        bounded = dict(perspective, hyperedge=str(hedge([edge[0], edge[1],
                       hedge([edge[2][0], *edge[2][1:limit + 1]]), edge[3]])))
        render_graph(bounded, graph['registry'])
    if perspective['title_en'] == 'Participation depends on care and practical support':
        st.info('Care-burden application · this perspective connects a reported participation barrier, '
                'proposed care responses and an account of family/community support. The sources retain their own contexts.')
        st.write('The simulation can compare care provision with timing/transport coordination and market constraints. '
                 'The existing care example already contains those three hypotheses. This graph supplies an inspectable '
                 'semantic basis for choosing and discussing them. Its option effects remain explicit scenario assumptions.')
        st.page_link('app_pages/investment_example.py', label='Open the care and access simulation example')
    matching = [c for c in graph['claims'] if c['passage_id'] in perspective['passage_ids']]
    selected_claim = st.selectbox('Inspect source statement', range(len(matching)),
                                  format_func=lambda i: matching[i]['reading_en'])
    for claim in [matching[selected_claim]]:
        if claim['passage_id'] in perspective['passage_ids']:
            with st.expander(claim['reading_en']):
                st.code(claim['framing'], language=None, wrap_lines=True)
                st.caption(claim['passage_id'])
                st.json(claim.get('metadata', {}), expanded=False)
    with st.expander('Perspective hyperedge and entity registry'):
        st.code(perspective['hyperedge'], language=None, wrap_lines=True)
        st.json(graph['registry'], expanded=False)
    st.download_button('Download semantic graph', json.dumps(graph, ensure_ascii=False, indent=2),
                       'nested_semantic_graph.json', 'application/json')
    st.download_button('Download simulation input draft',
                       json.dumps(scenario(graph, selected), ensure_ascii=False, indent=2),
                       'perspective_simulation_input.json', 'application/json')
    st.caption('Set mechanisms, parameters and initial conditions before running a simulation. '
               'Perspective families currently come from the accepted versioned mappings.')
