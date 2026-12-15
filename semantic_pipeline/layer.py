"""Shared whole-corpus semantic layer, preserving legacy claim identities.

Historical statements enter as unstructured propositions where arguments have
not been extracted. Accepted passage mappings enrich only identified claims.
Topic groups provide navigation until a perspective has been composed.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import pandas as pd
from .nested import build, scenario

ROOT = Path(__file__).resolve().parents[1]


def load_layer(root=ROOT):
    from perception_analysis import redact
    corpus = pd.read_csv(root / 'analysis/embeddings/claims_index.csv').fillna('')
    evidence = pd.read_csv(root / 'analysis/semantic_evidence.csv').fillna('')
    evidence = evidence.drop_duplicates('claim_id').set_index('claim_id').to_dict('index')
    accepted = json.loads((root / 'semantic_pipeline/data/perspective_readings.json').read_text(encoding='utf-8'))['readings']
    passages_path = root / 'analysis/semantic_evaluation/passages.jsonl'
    passages = [json.loads(line) for line in passages_path.read_text(encoding='utf-8').splitlines() if line.strip()] if passages_path.exists() else []
    accepted_by_pid = {r['passage_id']: r for r in accepted}
    mapped = {}
    for passage in passages:
        annotation = accepted_by_pid.get(passage['passage_id'])
        if annotation and hashlib.sha256(passage['text_es'].encode()).hexdigest() == annotation['source_text_sha256']:
            for cid in passage.get('legacy_claim_ids', []):
                mapped.setdefault(cid, []).append(annotation)
    rows = []
    for record in corpus.to_dict('records'):
        cid = record['claim_id']
        raw = str(record['source_sentence'])
        original = evidence.get(cid, {})
        metadata = {'legacy_claim_id': cid, 'issue': record['issue'],
                    'source_pdf': record['source_pdf'], 'page_index': record['source_page'],
                    'record_key': str(record['source_endpoint']) + ':' + str(record['source_record_id']),
                    'territory': record['zone'], 'source_text': redact(raw),
                    'evidence_review': str(original.get('review_status', 'unknown'))}
        base = {'passage_id': cid, 'source_text_sha256': hashlib.sha256(raw.encode()).hexdigest(),
                'summary_en': redact(str(record['gloss_en']) or raw),
                'subject_en': redact(str(original.get('subject_text', ''))) or 'Unspecified subject',
                'relation_en': redact(str(original.get('operator_text', ''))) or 'Unparsed assertion',
                'object_en': redact(str(original.get('object_text', ''))) or 'See source reading',
                'status': str(record['claim_type']) + ' / ' + str(record['modality']),
                'attribution_en': 'Recorded document assertion; individual speaker unspecified',
                'negation_en': [str(record['polarity'])], 'conditions_en': [], 'time_en': None,
                'perspective_family_en': 'Topic pending perspective composition · ' + str(record['issue']),
                'perspective_en': 'Uncomposed historical statement',
                'decision_question_en': 'What explanation and response does this account support?',
                'composition_status': 'requires_relational_interpretation', 'metadata': metadata}
        annotations = mapped.get(cid, [])
        if len(annotations) == 1:
            annotation = annotations[0]
            base.update({k: v for k, v in annotation.items() if k not in {'passage_id', 'source_text_sha256'}})
            base['metadata'] = dict(metadata, accepted_passage_id=annotation['passage_id'])
            base['composition_status'] = 'accepted_working_perspective'
        elif len(annotations) > 1:
            base['metadata']['mapping_conflict'] = [a['passage_id'] for a in annotations]
        rows.append(base)
    for passage in passages:
        annotation = accepted_by_pid.get(passage['passage_id'])
        if passage.get('source_kind') != 'listening_account' or annotation is None:
            continue
        if hashlib.sha256(passage['text_es'].encode()).hexdigest() != annotation['source_text_sha256']:
            continue
        rows.append(dict(annotation, composition_status='accepted_working_perspective',
                         metadata={'record_key': passage.get('source_record_key'),
                                   'source_kind': 'listening_account', 'source_text': redact(passage['text_es'])}))
    graph = build(rows)
    graph['coverage'] = {'claims': len(rows), 'composed_claims': sum(r['composition_status'] == 'accepted_working_perspective' for r in rows),
                         'pending_claims': sum(r['composition_status'] != 'accepted_working_perspective' for r in rows)}
    graph['generation'] = 'Whole-corpus nested representation with accepted source-matched enrichment; remaining topic groups await perspective composition.'
    return graph


def care_semantics(graph):
    care = next((p for p in graph['perspectives'] if p['title_en'] == 'Participation depends on care and practical support'), None)
    if care is None:
        return {'status': 'care perspective unavailable', 'claim_ids': []}
    result = scenario(graph, care['id'])
    result['claim_ids'] = care['passage_ids']
    result['hypothesis_links'] = {'care': 'source-supported working interpretation',
                                 'coordination': 'competing scenario explanation',
                                 'market': 'competing employment mechanism'}
    return result
