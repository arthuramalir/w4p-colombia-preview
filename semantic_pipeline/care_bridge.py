"""Explicit care-case evidence, mechanism, option and model-view register."""
from __future__ import annotations
import hashlib
import json


def build_care_bridge(config):
    from app_pages.care_governance import HYPOTHESES, OPTIONS, validate_config, option_parameters
    from app_pages.care_example_model import CLAIMS, load_evidence
    validate_config(config)
    nodes, links = [], []

    def add(key, kind, label, **fields):
        nodes.append(dict(id=key, kind=kind, label=label, **fields))

    def link(source, target, relation):
        links.append(dict(source=source, target=target, relation=relation))

    issues = [('care', 'Care & participation'), ('coordination', 'Access & coordination'),
              ('market', 'Livelihoods & markets')]
    for key, label in issues:
        add('issue:' + key, 'issue', label, basis='case issue taxonomy')
        h = HYPOTHESES[key]
        add('perspective:' + key, 'perspective', h['label'], basis='working interpretation',
            interpretation_en=h['evidence'], limits_en=h['challenge'])
        add('mechanism:' + key, 'mechanism', h['label'], basis='scenario hypothesis',
            feedback_question=h['test'], limits_en=h['challenge'])
        link('issue:' + key, 'perspective:' + key, 'contains')
        link('perspective:' + key, 'mechanism:' + key, 'motivates')
    evidence = load_evidence().drop_duplicates('claim_id').set_index('claim_id')
    for cid, label, reading in CLAIMS:
        row = evidence.loc[cid]
        source_id = 'source:' + str(row.source_pdf) + ':' + str(row.source_page)
        if not any(n['id'] == source_id for n in nodes):
            add(source_id, 'source', str(row.source_pdf), viewer_page=int(row.source_page) + 1,
                source_record=str(row.source_endpoint) + ':' + str(int(row.source_record_id)),
                basis='document source')
        add('claim:' + cid, 'claim', reading, basis='accepted working source reading',
            claim_id=cid, source_text=str(row.source_sentence),
            source_sha256=hashlib.sha256(str(row.source_sentence).encode()).hexdigest())
        link('claim:' + cid, source_id, 'supported_by')
        link('perspective:care', 'claim:' + cid, 'informed_by')
    add('source:perceptions:15', 'source', 'Recorded account 15', basis='recorded account context',
        limits_en='Undated account; connection to the women in the care report is unknown.')
    add('claim:account15', 'claim', 'Sales, capital and road access constrain the business',
        basis='working contextual summary', source_record='perceptions:15')
    link('claim:account15', 'source:perceptions:15', 'supported_by')
    for key in ('coordination', 'market'):
        link('perspective:' + key, 'claim:account15', 'contextual_support')
    for option, title in OPTIONS.items():
        add('option:' + option, 'option', title, basis='defined response alternative', option_id=option)
        for hypothesis in HYPOTHESES:
            h = HYPOTHESES[hypothesis]
            view_id = 'view:' + hypothesis + ':' + option
            params = option_parameters(dict(config, hypothesis=hypothesis), option)
            add(view_id, 'model_view', title + ' · ' + hypothesis,
                basis='quantified exploratory assumption', hypothesis=hypothesis, option=option,
                population='invented care-case perspective groups; employment uses synthetic pilot',
                horizon='four quarters for participation; 12 months for paid work',
                parameters={'access': params['access'], 'employment_multiplier': h['work_multiplier'][option]},
                units={'access': 'unit-scale model access increment', 'employment_multiplier': 'dimensionless'},
                uncertainty='scenario alternatives; no calibrated probability distribution',
                evidence_dependency_group='CARE-NECOCLI-001 shared documentary and synthetic inputs',
                revision_trigger=h['test'], implementation='care_governance.option_parameters / option_results')
            link('mechanism:' + hypothesis, view_id, 'informs_assumption')
            link('option:' + option, view_id, 'evaluated_under')
    payload = {'schema_version': 'care_semantic_model_bridge_v1', 'nodes': nodes, 'links': links,
               'active_hypothesis': config['hypothesis'], 'active_config': dict(config),
               'working_basis': 'Accounts accepted as true prototype inputs; numerical effects are scenario assumptions.'}
    payload['snapshot_id'] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return payload
