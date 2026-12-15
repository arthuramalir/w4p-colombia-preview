"""Scenario-based minimax regret; all default inputs are synthetic assumptions."""
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from financial_layer.model import portfolio_zones


def load_robust_scenarios() -> pd.DataFrame:
    return pd.read_csv(Path(__file__).parent / "data" / "robust_scenarios.csv")


def compare_robust_portfolios(data, scenarios, budget_cop, min_delivery_zones=0):
    """Return ranking and long-form audit, using scenario-specific feasible oracles.

    Candidates must fit every scenario. Each oracle can choose any subset feasible
    in its own scenario. BAU is exempt from new-delivery coverage and has zero
    *incremental* outcome, not zero existing activity. No scenario probabilities.
    """
    packages = data["packages"].set_index("package_id")
    ids = list(packages.index)
    required = {"scenario_id", "package_id", "effect_case", "effect_multiplier", "cost_case"}
    if scenarios.empty or not required.issubset(scenarios.columns):
        raise ValueError("Select at least one complete scenario.")
    if not np.isfinite(budget_cop) or budget_cop < 0:
        raise ValueError("Budget must be finite and nonnegative.")
    if scenarios[list(required)].isna().any().any():
        raise ValueError("Scenario inputs cannot be missing.")
    if scenarios.duplicated(["scenario_id", "package_id"]).any():
        raise ValueError("Duplicate scenario/package inputs.")
    multipliers = pd.to_numeric(scenarios["effect_multiplier"], errors="raise")
    if not np.isfinite(multipliers).all() or (multipliers < 0).any():
        raise ValueError("Effect multipliers must be finite and nonnegative.")
    for _, group in scenarios.groupby("scenario_id"):
        if set(group.package_id) != set(ids):
            raise ValueError("Every scenario must explicitly cover every package.")
    if not scenarios.effect_case.isin(["low", "base", "high"]).all():
        raise ValueError("Unknown effect case.")
    if not scenarios.cost_case.isin(["low", "base", "high"]).all():
        raise ValueError("Unknown cost case.")
    effects = data["effects"].set_index(["package_id", "case"])
    rows = []
    for scenario_id, group in scenarios.groupby("scenario_id", sort=False):
        values, costs = {}, {}
        for row in group.itertuples(index=False):
            effect = effects.loc[(row.package_id, row.effect_case)]
            values[row.package_id] = float(effect.n_supported * effect.effect_pp / 100 * float(row.effect_multiplier))
            costs[row.package_id] = float(packages.loc[row.package_id, f"cost_{row.cost_case}_cop"])
        for size in range(len(ids) + 1):
            for chosen in combinations(ids, size):
                coverage_ok = not chosen or len(portfolio_zones(data, list(chosen))) >= min_delivery_zones
                cash = sum(costs[i] for i in chosen)
                rows.append(dict(
                    scenario_id=scenario_id, package_ids=";".join(chosen),
                    portfolio=" + ".join(chosen) if chosen else "BAU / no new package",
                    grant_cop=cash, transitions=sum(values[i] for i in chosen),
                    feasible=coverage_ok and cash <= budget_cop,
                ))
    audit = pd.DataFrame(rows)
    oracle = audit[audit.feasible].groupby("scenario_id").transitions.max()
    audit["scenario_best_transitions"] = audit.scenario_id.map(oracle)
    audit["regret"] = (audit.scenario_best_transitions - audit.transitions).where(audit.feasible)
    robust_ids = audit.groupby("package_ids").feasible.all()
    audit["robust_feasible"] = audit.package_ids.map(robust_ids)
    feasible = audit[audit.robust_feasible]
    summary = feasible.groupby(["package_ids", "portfolio"], as_index=False).agg(
        worst_regret=("regret", "max"), worst_transitions=("transitions", "min"),
        best_transitions=("transitions", "max"), max_grant_cop=("grant_cop", "max"),
    )
    summary = summary.sort_values(
        ["worst_regret", "max_grant_cop", "portfolio"], kind="stable"
    ).reset_index(drop=True)
    summary["minimax_tie"] = np.isclose(summary.worst_regret, summary.worst_regret.min(), rtol=0, atol=1e-9)
    return summary, audit
