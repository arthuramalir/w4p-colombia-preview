"""Reproducible comparison of competing care mechanisms under shared settings."""
from copy import deepcopy


def compare_mechanisms(config):
    from app_pages.care_governance import HYPOTHESES, option_results, validate_config
    validate_config(config)
    comparisons = []
    for key, hypothesis in HYPOTHESES.items():
        settings = dict(config, hypothesis=key)
        options, _ = option_results(settings)
        comparisons.append({'hypothesis': key, 'label': hypothesis['label'],
                            'config': settings, 'options': options,
                            'feedback_question': hypothesis['test'],
                            'assumptions': {'access': deepcopy(hypothesis['access']),
                                            'employment_multiplier': deepcopy(hypothesis['work_multiplier'])}})
    return {'version': 'care_mechanism_comparison_v1', 'active_hypothesis': config['hypothesis'],
            'shared_settings': {k: v for k, v in config.items() if k != 'hypothesis'},
            'basis': 'synthetic scenario assumptions', 'comparisons': comparisons,
            'selection_rule': 'No automatic ranking; compare costs, paid work, participation and fairness.'}
