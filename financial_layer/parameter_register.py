"""Evidence contracts and immutable local snapshots for portfolio parameters."""
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from uuid import uuid4

BASES = ('Unresolved', 'Extracted source quantity', 'Provider quote / financial record',
         'External evaluation estimate', 'Elicited judgment', 'Planning assumption', 'Decision preference')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def review_parameter(parameter, *, basis, source, graph_ref, reviewer, evidence_date, rationale, low, high):
    """Record an attributed human review, never automatic verification of a source."""
    value = parameter['value']
    if value is None or not math.isfinite(float(value)):
        raise ValueError('An unresolved value cannot be reviewed as quantified.')
    if basis not in BASES or basis == 'Unresolved':
        raise ValueError('Select a quantified evidence basis.')
    if not reviewer.strip() or not rationale.strip():
        raise ValueError('Record a reviewer and rationale.')
    if basis in BASES[1:4] and (not source.strip() or not evidence_date.strip()):
        raise ValueError('Source-backed quantities require a source reference and evidence date.')
    if evidence_date.strip():
        date.fromisoformat(evidence_date)
    if not all(math.isfinite(float(v)) for v in (low, high)) or not low <= value <= high:
        raise ValueError('The sensitivity range must be finite and contain the current value.')
    return {'parameter_digest': digest(parameter), 'basis': basis, 'source_reference': source.strip(),
            'graph_reference_unverified': graph_ref.strip(), 'reviewer': reviewer.strip(),
            'evidence_date': evidence_date.strip(), 'rationale': rationale.strip(),
            'sensitivity_low': low, 'sensitivity_high': high,
            'range_meaning': 'user-entered sensitivity range; not a confidence interval or Gaussian SD',
            'recorded_at_utc': datetime.now(timezone.utc).isoformat()}


def register_rows(parameters, reviews):
    rows = []
    for parameter in parameters:
        review = reviews.get(parameter['id'])
        status = ('Unresolved' if parameter['value'] is None else 'Unreviewed draft')
        if review:
            status = 'Review recorded' if review['parameter_digest'] == digest(parameter) else 'Review stale: value or scope changed'
        rows.append({**parameter, 'status': status, 'review': review})
    return rows


def snapshot(parameters, reviews, proposal):
    payload = {'schema_version': 'portfolio_parameter_register_v1',
               'created_at_utc': datetime.now(timezone.utc).isoformat(),
               'parameters': register_rows(parameters, reviews), 'proposal': proposal,
               'institutional_status': 'local draft; no funding authorization',
               'review_meaning': 'attributed user review, not independently verified evidence'}
    return {**payload, 'content_sha256': digest(payload)}


def save_snapshot(record, directory, prefix='care-parameters'):
    if not prefix or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in prefix):
        raise ValueError('Invalid snapshot filename prefix.')
    payload = {k: v for k, v in record.items() if k != 'content_sha256'}
    if record.get('content_sha256') != digest(payload):
        raise ValueError('Snapshot integrity check failed.')
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{prefix}-{uuid4().hex}.json"
    with path.open('x', encoding='utf-8') as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return path
