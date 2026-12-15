"""Versioned fixture -> Gaussian update -> existing financial enumerator."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from financial_layer.bayesian import update_beliefs
from financial_layer.black_litterman import posterior as bl_posterior
from financial_layer.model import enumerate_employment_portfolios
from financial_layer.parameter_register import digest, register_rows

FIXTURE = Path(__file__).parent / 'data' / 'bayesian_fixture_v1.json'
MODEL_VERSION = 'integrated_bayesian_allocation_v2'


def load_fixture(path=FIXTURE):
    fixture = json.loads(Path(path).read_text(encoding='utf-8'))
    validate_fixture(fixture)
    return fixture


def validate_fixture(f):
    if f['schema_version'] != 1 or f['provenance'] != 'synthetic' or f['currency'] != 'COP' or f['horizon_months'] != 12:
        raise ValueError('Unsupported fixture contract.')
    for collection in ['parameters', 'packages', 'cost_lines', 'cohorts']:
        ids = [x['id'] for x in f[collection]]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError('Fixture IDs must be unique: ' + collection)
    n = len(f['parameters'])
    for p in f['parameters']:
        if p['unit'] != 'additional_outcomes' or not np.isfinite([p['mean'], p['sd']]).all() or p['sd'] <= 0:
            raise ValueError('Invalid prior parameter.')
    costs = {x['id']: x for x in f['cost_lines']}
    for line in costs.values():
        if not np.isfinite([line['quantity'], line['unit_cost_cop']]).all() or min(line['quantity'], line['unit_cost_cop']) < 0:
            raise ValueError('Invalid cost line.')
    cohorts = {c['id']: c for c in f['cohorts']}
    if len({c['disjoint_group'] for c in cohorts.values()}) != len(cohorts):
        raise ValueError('This fixture requires explicitly disjoint cohorts.')
    for c in cohorts.values():
        if type(c['n']) is not int or c['n'] <= 0:
            raise ValueError('Invalid cohort size.')
    ids = {p['id'] for p in f['packages']}
    exclusions = [set(g) for g in f['mutually_exclusive_groups']]
    if any(not g <= ids for g in exclusions):
        raise ValueError('Unknown package in exclusion.')
    for p in f['packages']:
        if len(p['weights']) != n or not np.isfinite(p['weights']).all() or p['cohort_id'] not in cohorts:
            raise ValueError('Invalid package mapping.')
        if not p['cost_line_ids'] or len(set(p['cost_line_ids'])) != len(p['cost_line_ids']) or not set(p['cost_line_ids']) <= costs.keys():
            raise ValueError('Invalid package cost references.')
    for i, a in enumerate(f['packages']):
        for b in f['packages'][i+1:]:
            if (a['cohort_id'] == b['cohort_id'] or set(a['cost_line_ids']) & set(b['cost_line_ids'])) and not any({a['id'], b['id']} <= g for g in exclusions):
                raise ValueError('Overlapping cohorts or shared cost lines require mutual exclusion.')
    v = f['view']
    if len(v['weights']) != n or not np.isfinite(v['weights']).all() or not np.any(v['weights']) or not np.isfinite([v['mean'], v['sd']]).all() or v['sd'] <= 0:
        raise ValueError('Invalid numerical view.')
    if v['unit'] != 'additional_outcomes' or v['independent_of_prior'] is not True:
        raise ValueError('Only independent views in common units are supported.')
    if not math.isfinite(f['budget_cop']) or f['budget_cop'] < 0 or any(not math.isfinite(s) or s <= 0 for s in f['sensitivity_view_sd']):
        raise ValueError('Invalid budget or sensitivity range.')


def package_costs(f):
    lines = {l['id']: l['quantity'] * l['unit_cost_cop'] for l in f['cost_lines']}
    return {p['id']: sum(lines[k] for k in p['cost_line_ids']) for p in f['packages']}


def financial_adapter(f, means):
    """Reuse grant accounting/enumeration; internal low/base/high repeat the same mean.

    These compatibility cases are not uncertainty estimates and are not exposed.
    Joint uncertainty is calculated separately from the mapped covariance.
    """
    costs = package_costs(f)
    cohorts = {c['id']: c['n'] for c in f['cohorts']}
    packages, effects, ledger = [], [], []
    for p, mean in zip(f['packages'], means):
        packages.append({'package_id': p['id'], 'cost_base_cop': costs[p['id']],
                         'delivery_coverage': True, 'zones_list': [f['territory']]})
        for case in ['low', 'base', 'high']:
            effects.append({'package_id': p['id'], 'case': case, 'n_supported': cohorts[p['cohort_id']],
                            'effect_pp': float(mean) * 100 / cohorts[p['cohort_id']]})
        ledger.append({'package_id': p['id'], 'cost_type': 'grant', 'amount_cop': costs[p['id']],
                       'repayment_amount_cop': 0., 'quantity': 0., 'resource_value_cop': 0.})
    return {'packages': pd.DataFrame(packages), 'effects': pd.DataFrame(effects), 'ledger': pd.DataFrame(ledger)}


def allocate(f, mean, covariance, budget):
    raw = enumerate_employment_portfolios(financial_adapter(f, mean), budget,
                                         mutually_exclusive_groups=f['mutually_exclusive_groups'])
    ids = [p['id'] for p in f['packages']]
    results = []
    for r in raw.to_dict('records'):
        selected = r['package_ids'].split(';') if r['package_ids'] else []
        x = np.array([int(i in selected) for i in ids])
        results.append({'package_ids': selected, 'portfolio': ' + '.join(selected) or 'Continue current activity',
                        'grant_cop': r['grant_cop'], 'unallocated_cop': budget-r['grant_cop'],
                        'participants': r['n_supported'], 'expected_additional_outcomes': float(x @ mean),
                        'parameter_sd': float(np.sqrt(max(0., x @ covariance @ x)))})
    # Numerical tolerance preserves genuine mean ties before preferring lower cost.
    results.sort(key=lambda r: (-round(r['expected_additional_outcomes'], 10), r['grant_cop'], r['portfolio']))
    return results


def run_allocation(fixture, budget_cop=None, view_mean=None, view_sd=None, apply_view=True,
                   registered_views=None, prior_mean_covariance=None):
    f = deepcopy(fixture)
    if budget_cop is not None:
        f['budget_cop'] = budget_cop
    if view_mean is not None:
        f['view']['mean'] = view_mean
    if view_sd is not None:
        f['view']['sd'] = view_sd
    validate_fixture(f)
    prior = np.array([p['mean'] for p in f['parameters']])
    covariance = np.diag([p['sd'] ** 2 for p in f['parameters']])
    if prior_mean_covariance is not None:
        covariance = np.asarray(prior_mean_covariance, dtype=float)
    v = f['view']
    default_view = registered_views is None
    if not default_view and (view_mean is not None or view_sd is not None):
        raise ValueError('Use registered view values or single-view overrides, not both.')
    if default_view:
        registered_views = {'P': [v['weights']], 'q': [v['mean']], 'omega': [[v['sd'] ** 2]],
                            'ids': [v['id']], 'basis': [v['basis']], 'independent_of_prior': True}
    if registered_views.get('independent_of_prior') is not True:
        raise ValueError('This formulation requires view errors independent of prior errors.')
    P = np.asarray(registered_views['P'], dtype=float)
    q = np.asarray(registered_views['q'], dtype=float)
    omega = np.asarray(registered_views['omega'], dtype=float)
    ids = registered_views['ids']
    if len(ids) != len(q) or len(set(ids)) != len(ids) or len(registered_views['basis']) != len(ids):
        raise ValueError('Each view needs a unique ID and explicit provenance basis.')
    if set(ids).intersection(p['id'] for p in f['parameters']) or any(not isinstance(b,str) or not b.strip() for b in registered_views['basis']):
        raise ValueError('View IDs must differ from prior parameter IDs and provenance bases must be nonempty strings.')
    # Validate supplied views even when their application is switched off.
    updated = bl_posterior(prior, covariance, P, q, omega)
    registered_views = {**registered_views, 'P': P.tolist(), 'q': q.tolist(), 'omega': omega.tolist()}
    posterior, posterior_cov = (updated['mean'], updated['mean_covariance']) if apply_view else (prior.copy(), covariance.copy())
    mapping = np.array([p['weights'] for p in f['packages']], dtype=float)
    pm, pc = mapping @ prior, mapping @ covariance @ mapping.T
    qm, qc = mapping @ posterior, mapping @ posterior_cov @ mapping.T
    before, after = allocate(f, pm, pc, f['budget_cop']), allocate(f, qm, qc, f['budget_cop'])
    sensitivity = []
    for sd in (f['sensitivity_view_sd'] if default_view else []):
        sm, sc = update_beliefs(prior, covariance, v['weights'], v['mean'], sd)
        best = allocate(f, mapping @ sm, mapping @ sc @ mapping.T, f['budget_cop'])[0]
        sensitivity.append({'view_sd': sd, **best})
    scope = f"{f['territory']}; {f['horizon_months']} months; {f['comparator']}"
    params = [{'id': p['id'], 'label': p['id'], 'value': p['mean'], 'unit': p['unit'],
               'role': 'Synthetic prior mean', 'scope': scope, 'basis': p['basis'],
               'sd': float(np.sqrt(covariance[i,i])), 'rationale': p['rationale']}
              for i,p in enumerate(f['parameters'])]
    for i,view_id in enumerate(ids):
        params.append({'id': view_id, 'label': view_id, 'value': float(q[i]), 'unit': 'additional_outcomes',
                       'role': 'Numerical view', 'scope': scope, 'basis': registered_views['basis'][i],
                       'sd': float(np.sqrt(omega[i,i])), 'weights': P[i].tolist(),
                       'evidence_reference': v['evidence_reference'] if default_view else None})
    bounds = {c['id']: c['n'] for c in f['cohorts']}
    diagnostics = [p['id'] for p, mu in zip(f['packages'], qm) if not -bounds[p['cohort_id']] <= mu <= bounds[p['cohort_id']]]
    payload = {'model_version': MODEL_VERSION, 'inference_version': 'black_litterman_multiview_v1',
               'black_litterman_contract': {'prior_mean_covariance': covariance.tolist(),
                   'registered_views': registered_views, 'used_view_gain': updated['gain'].tolist() if apply_view else None,
                   'prior_type': 'explicit_outcome_prior; no market-equilibrium claim',
                   'covariance_meaning': 'uncertainty about expected incremental outcomes; not realised delivery risk'},
               'created_at_utc': datetime.now(timezone.utc).isoformat(),
               'fixture_id': f['fixture_id'], 'fixture_sha256': digest(fixture), 'inputs': f, 'view_applied': apply_view,
               'parameter_register': register_rows(params, {}),
               'underlying_prior_mean': prior.tolist(), 'underlying_prior_covariance': covariance.tolist(),
               'underlying_posterior_mean': posterior.tolist(), 'underlying_posterior_covariance': posterior_cov.tolist(),
               'package_prior_mean': pm.tolist(), 'package_prior_covariance': pc.tolist(),
               'package_posterior_mean': qm.tolist(), 'package_posterior_covariance': qc.tolist(),
               'prior_portfolios': before, 'posterior_portfolios': after, 'sensitivity_if_view_applied': sensitivity,
               'out_of_bounds_posterior_means': diagnostics,
               'decision_rule': 'Maximise expected additional outcomes; ties within 1e-10 use smaller grant then stable ID order',
               'status': 'synthetic research calculation; no institutional funding authorization'}
    return {**payload, 'content_sha256': digest(payload)}
