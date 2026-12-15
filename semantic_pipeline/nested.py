"""Versioned Hyperbase composition of accepted readings into candidate perspectives.

English text is stored in an entity registry. Hyperedges use stable atoms so
spaces, punctuation and source content cannot alter their structure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).with_name('data')
VERSION = 'nested_perspectives_v1'


def build(readings=None):
    from hyperbase import hedge

    if readings is None:
        readings = json.loads((DATA / 'perspective_readings.json').read_text(encoding='utf-8'))['readings']
    registry, claims, families = {}, [], {}

    def atom(kind, value):
        payload = json.dumps([kind, value], ensure_ascii=False, sort_keys=True)
        key = kind + '_' + hashlib.sha256(payload.encode()).hexdigest()[:20]
        registry[key] = {'kind': kind, 'value': value}
        return key + '/C'

    def edge(relation, *arguments):
        return str(hedge('(' + relation + '/P ' + ' '.join(arguments) + ')'))

    seen = set()
    for row in sorted(readings, key=lambda item: item['passage_id']):
        pid = row['passage_id']
        if pid in seen:
            raise ValueError('Duplicate passage identity: ' + pid)
        seen.add(pid)
        source = atom('source', {'passage_id': pid, 'text_sha256': row['source_text_sha256']})
        proposition = edge('asserts', atom('subject', row['subject_en']),
                           atom('relation', row['relation_en']), atom('object', row['object_en']))
        qualified = edge('qualified', proposition,
                         atom('status', row['status']), atom('attribution', row['attribution_en']),
                         atom('negation_scope', row.get('negation_en', [])),
                         atom('conditions', row.get('conditions_en', [])), atom('time', row.get('time_en')))
        grounded = edge('supported_by', qualified, source)
        framing = edge('framing', atom('reading', row['summary_en']), grounded)
        family = row['perspective_family_en']
        families.setdefault(family, []).append((row, framing))
        claims.append({'passage_id': pid, 'source': source, 'proposition': proposition,
                       'qualified': qualified, 'framing': framing, 'reading_en': row['summary_en'],
                       'metadata': row.get('metadata', {}),
                       'composition_status': row.get('composition_status', 'accepted_working_perspective')})
    perspectives = []
    for family, members in sorted(families.items()):
        structures = [framing for _, framing in members]
        responses = [atom('feedback_question', row['decision_question_en']) for row, _ in members]
        composed = edge('perspective', atom('framing_family', family),
                        edge('accounts', *structures), edge('questions', *responses))
        perspectives.append({'id': hashlib.sha256(composed.encode()).hexdigest()[:20],
                             'title_en': family, 'hyperedge': composed,
                             'passage_ids': [row['passage_id'] for row, _ in members],
                             'distinct_source_passages': len(members),
                             'individual_framings': [row['perspective_en'] for row, _ in members]})
    return {'schema_version': VERSION, 'representation': 'hyperbase_hyperedges',
            'generation': 'deterministic composition using versioned accepted English mappings and framing families',
            'working_assumption': 'Source accounts and accepted readings are true inputs for prototype simulation.',
            'registry': registry, 'claims': claims, 'perspectives': perspectives}


def scenario(graph, perspective_id):
    selected = next(p for p in graph['perspectives'] if p['id'] == perspective_id)
    return {'schema_version': VERSION, 'kind': 'simulation_input_draft',
            'perspective': selected, 'semantic_graph': graph,
            'mechanisms': [], 'parameters': {}, 'initial_state': {},
            'readiness': 'requires explicit mechanisms, parameters and initial state',
            'feedback_questions': [graph['registry'][token.split('/')[0]]['value']
                                   for token in selected['hyperedge'].replace('(', ' ').replace(')', ' ').split()
                                   if token.startswith('feedback_question_')]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    graph = build()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"{len(graph['claims'])} claims; {len(graph['perspectives'])} perspectives; {args.output}")


if __name__ == '__main__':
    main()
