#!/usr/bin/env python
"""Contract and arithmetic checks for the synthetic employment spine.

These protect the guarantees the decision object relies on:
  1. the cohort keeps baseline eligibility and missingness honest;
  2. grant lines reconcile exactly to package base cost;
  3. the base effect table matches the cohort contrast;
  4. intervals contain their point estimates;
  5. package tables include measurement-only packages;
  6. portfolio enumeration respects grant cash and reports undefined cost
     per transition when the modeled effect is zero.

Run:  python financial_layer/test_employment_spine.py
"""

from __future__ import annotations

import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from financial_layer.model import (  # noqa: E402
    cohort_transition_summary,
    employment_portfolio_metrics,
    enumerate_employment_portfolios,
    load_employment_spine,
    package_employment_table,
    package_effect_estimates,
)


def check_cohort(spine: dict) -> None:
    cohort = spine["cohort"]
    assert cohort["person_id"].is_unique
    assert cohort["in_paid_work_baseline"].eq(0).all()
    completed = cohort["followup_completed"].eq(1)
    assert cohort.loc[completed, "in_paid_work_12m"].notna().all()
    assert cohort.loc[~completed, "in_paid_work_12m"].isna().all()
    summary = cohort_transition_summary(cohort)
    assert summary["n_assigned"].sum() == len(cohort)
    assert summary["n_followup"].sum() == int(completed.sum())
    assert summary["transition_rate"].between(0, 1).all()
    assert (summary["wilson_low"] <= summary["transition_rate"]).all()
    assert (summary["transition_rate"] <= summary["wilson_high"]).all()


def check_reconciliation(spine: dict) -> None:
    packages = spine["packages"]
    ledger = spine["ledger"]
    grant = (
        ledger[ledger["cost_type"].eq("grant")]
        .groupby("package_id")["amount_cop"]
        .sum()
    )
    expected = packages.set_index("package_id")["cost_base_cop"]
    for package_id, value in expected.items():
        assert int(grant.loc[package_id]) == int(value), package_id
    investments = ledger[ledger["cost_type"].eq("investment")]
    unrecovered = (investments["amount_cop"] - investments["repayment_amount_cop"]).clip(lower=0)
    assert unrecovered.sum() >= 0
    assert not ledger.duplicated(subset=["ledger_id", "line_id"]).any()


def check_effects(spine: dict) -> None:
    cohort = spine["cohort"]
    effects = spine["effects"]
    base = effects[effects["case"].eq("base")].set_index("package_id")
    estimates = package_effect_estimates(cohort)
    assert not estimates.empty
    for row in estimates.itertuples(index=False):
        expected = 100 * (row.supported_rate - row.comparison_rate)
        assert abs(base.loc[row.package_id, "effect_pp"] - expected) <= 0.005
        assert row.effect_pp_low <= row.effect_pp <= row.effect_pp_high
    for package_id in effects["package_id"].unique():
        cases = effects[effects["package_id"].eq(package_id)]
        assert set(cases["case"]) == {"low", "base", "high"}, package_id
        low = float(cases.loc[cases["case"].eq("low"), "effect_pp"].iloc[0])
        high = float(cases.loc[cases["case"].eq("high"), "effect_pp"].iloc[0])
        assert low <= high, package_id


def check_package_table(spine: dict) -> None:
    table = package_employment_table(spine)
    packages = spine["packages"]
    assert list(table["package_id"]) == list(packages["package_id"])
    assert table["cost_per_transition_cop"].dropna().ge(0).all()
    assert (table["effect_pp_low"] <= table["effect_pp_base"]).all()
    assert (table["effect_pp_base"] <= table["effect_pp_high"]).all()
    m1 = table[table["package_id"].eq("M1")]
    assert len(m1) == 1
    assert int(m1["n_assigned"].iloc[0]) == 0
    assert float(m1["incremental_transitions"].iloc[0]) == 0.0
    assert math.isnan(float(m1["cost_per_transition_cop"].iloc[0]))


def check_portfolios(spine: dict) -> None:
    budget = 45_000_000
    ranked = enumerate_employment_portfolios(spine, budget)
    assert not ranked.empty
    assert (ranked["grant_cop"] <= budget).all()
    for row in ranked.itertuples(index=False):
        assert row.maximin_transitions == min(
            row.incremental_transitions_low,
            row.incremental_transitions_base,
            row.incremental_transitions_high,
        )
        if row.incremental_transitions_base == 0:
            assert math.isnan(row.cost_per_transition_cop)

    selected = employment_portfolio_metrics(spine, ["A1", "A3", "M1"])
    assert selected["grant_cop"] == 45_000_000
    assert selected["incremental_transitions"] > 0
    assert selected["cost_per_transition_cop"] > 0

    empty = employment_portfolio_metrics(spine, [])
    assert empty["grant_cop"] == 0
    assert empty["incremental_transitions"] == 0
    assert math.isnan(empty["cost_per_transition_cop"])


def main() -> int:
    spine = load_employment_spine()
    checks = [
        ("cohort and intervals", check_cohort),
        ("ledger reconciliation", check_reconciliation),
        ("effect table", check_effects),
        ("package table", check_package_table),
        ("portfolio enumeration", check_portfolios),
    ]
    failures = 0
    for label, check in checks:
        try:
            check(spine)
            print(f"  ✓ {label}")
        except AssertionError as error:
            failures += 1
            print(f"  ✗ {label}: {error}")
    print(f"\n{len(checks) - failures}/{len(checks)} employment-spine checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
