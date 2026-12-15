"""Independent numerical checks for robust portfolio decisions. Run directly."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from financial_layer.robust import compare_robust_portfolios, load_robust_scenarios
from financial_layer.model import load_employment_spine


def main():
    # Budget permits A or B, not both. Outcomes: A=(10,2), B=(6,5).
    # Benchmarks=(10,5); regret A=(0,3), B=(4,0).
    # Minimax selects A (3<4); maximin selects B (5>2).
    packages = pd.DataFrame([
        dict(package_id=i, cost_base_cop=10, cost_low_cop=10,
             cost_high_cop=20, delivery_coverage=True, zones_list=["zone"])
        for i in ["A", "B"]
    ])
    effects = pd.DataFrame([
        dict(package_id=i, case=c, n_supported=100, effect_pp=v)
        for i, values in [("A", (10, 2)), ("B", (6, 5))]
        for c, v in zip(["base", "low"], values)
    ])
    data = dict(packages=packages, effects=effects)
    inputs = pd.DataFrame([
        dict(scenario_id=s, package_id=i, effect_case=c, effect_multiplier=1, cost_case="base")
        for s, c in [("s1", "base"), ("s2", "low")] for i in ["A", "B"]
    ])
    ranking, audit = compare_robust_portfolios(data, inputs, 10)
    assert ranking.iloc[0].package_ids == "A"
    assert ranking.iloc[0].worst_regret == 3
    assert ranking.sort_values("worst_transitions").iloc[-1].package_ids == "B"
    assert audit[audit.package_ids.eq("B")].regret.tolist() == [4, 0]
    assert compare_robust_portfolios(data, inputs[inputs.scenario_id.eq("s2")], 10)[0].iloc[0].package_ids == "B"
    stressed = inputs.copy()
    stressed.loc[(stressed.scenario_id == "s2") & (stressed.package_id == "A"), "cost_case"] = "high"
    ranking, audit = compare_robust_portfolios(data, stressed, 10)
    assert "A" not in ranking.package_ids.tolist()
    assert audit[audit.scenario_id.eq("s1")].scenario_best_transitions.eq(10).all()
    assert audit[~audit.feasible].regret.isna().all()
    assert compare_robust_portfolios(data, inputs, 0, 2)[0].package_ids.tolist() == [""]
    negative = dict(data, effects=effects.assign(effect_pp=-1))
    assert compare_robust_portfolios(negative, inputs, 10)[0].iloc[0].package_ids == ""
    zero = inputs.assign(effect_multiplier=0)
    assert compare_robust_portfolios(data, zero, 10)[0].minimax_tie.all()
    for bad in [inputs.iloc[:-1], pd.concat([inputs, inputs.iloc[:1]]),
                inputs.assign(effect_multiplier=float("nan")), inputs.assign(effect_case="unknown")]:
        try:
            compare_robust_portfolios(data, bad, 10)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid inputs accepted")
    real = load_employment_spine()
    ranking, audit = compare_robust_portfolios(real, load_robust_scenarios(), 45_000_000)
    assert len(audit) == 256 * 5
    assert (ranking.max_grant_cop <= 45_000_000).all()
    assert "" in ranking.package_ids.tolist()
    assert (audit.loc[audit.feasible, "regret"] >= -1e-9).all()
    print("Robust checks passed: hand-calculated regret, maximin difference, feasibility, BAU, negative outcomes, ties, scenario selection, validation, 1,280-row audit.")
    print(ranking.head(3).to_string(index=False))


if __name__ == "__main__":
    main()
