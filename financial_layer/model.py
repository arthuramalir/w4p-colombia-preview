"""Small, auditable calculations for the synthetic-first financial layer.

This module does not estimate real costs or causal effects. Its data files are
explicitly synthetic demonstrations; calculations only combine those inputs.
"""

from __future__ import annotations

import math
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd


DATA_DIR = Path(__file__).resolve().parent / "data"
PROJECT_DIR = Path(__file__).resolve().parents[1]
COST_CASES = {"Low": "low", "Base": "base", "High": "high"}
INDICATORS = {
    "women_completers": {
        "label": "Women completing ≥2 sessions",
        "unit": "unique people",
        "normalizer": 100.0,
    },
    "prototype_milestones": {
        "label": "Teams reaching prototype milestone",
        "unit": "teams",
        "normalizer": 10.0,
    },
    "followup_records": {
        "label": "Cohort follow-up records",
        "unit": "records",
        "normalizer": 6.0,
    },
}


def load_data() -> dict[str, pd.DataFrame]:
    """Load the versioned synthetic demonstration tables from this package."""
    names = (
        "packages",
        "cost_lines",
        "consequences",
        "cash_flow_profiles",
        "scenarios",
        "scenario_multipliers",
        "preference_scenarios",
    )
    data = {name: pd.read_csv(DATA_DIR / f"{name}.csv") for name in names}
    packages = data["packages"]
    packages["delivery_coverage"] = (
        packages["delivery_coverage"].astype(str).str.lower().eq("true")
    )
    packages["horizon_months"] = pd.to_numeric(
        packages["horizon_months"], errors="raise"
    ).astype(int)
    packages["zones_list"] = packages["zones"].fillna("").apply(
        lambda value: [zone.strip() for zone in str(value).split(";") if zone.strip()]
    )
    for column in ("cost_low_cop", "cost_base_cop", "cost_high_cop"):
        packages[column] = pd.to_numeric(packages[column], errors="raise").astype(int)
    data["cost_lines"]["amount_base_cop"] = pd.to_numeric(
        data["cost_lines"]["amount_base_cop"], errors="raise"
    ).astype(int)
    data["cost_lines"]["resource_value_cop"] = pd.to_numeric(
        data["cost_lines"]["resource_value_cop"], errors="raise"
    ).astype(int)
    data["cost_lines"]["quantity"] = pd.to_numeric(
        data["cost_lines"]["quantity"], errors="raise"
    )
    data["cost_lines"]["assumed_cost_bearer"] = data["cost_lines"]["cost_type"].map({
        "cash_direct": "Funder (synthetic assumption)",
        "cash_admin": "Funder (synthetic assumption)",
        "in_kind": "Delivery partner (synthetic assumption)",
        "participant_time": "Participants (unpriced synthetic hours)",
    }).fillna("Unspecified synthetic bearer")
    data["cost_lines"]["financial_status"] = "synthetic_estimate"
    data["consequences"][["low", "base", "high"]] = data["consequences"][
        ["low", "base", "high"]
    ].apply(pd.to_numeric, errors="raise")
    data["cash_flow_profiles"]["share"] = pd.to_numeric(
        data["cash_flow_profiles"]["share"], errors="raise"
    )
    data["scenario_multipliers"]["multiplier"] = pd.to_numeric(
        data["scenario_multipliers"]["multiplier"], errors="raise"
    )
    for column in ("women_weight", "prototype_weight", "followup_weight"):
        data["preference_scenarios"][column] = pd.to_numeric(
            data["preference_scenarios"][column], errors="raise"
        )
    return data


def observed_job_data_check(path: Path | None = None) -> pd.DataFrame:
    """Return one source-derived row per KPI record with transparent job checks.

    Shares are calculated only when the reported total is positive and the
    subgroup count is present. A positive denominator with a subgroup count
    larger than the total still has a mathematical share, but is flagged as
    inconsistent so it cannot be mistaken for a plausible value.
    """
    source_path = path or PROJECT_DIR / "analysis" / "synthetic_kpis.csv"
    raw = pd.read_csv(source_path)
    required = {
        "source_record_id", "network_name", "quarter", "zone_name",
        "jobs_total", "jobs_women", "jobs_youth", "validation_status",
        "validated", "data_quality_flags",
    }
    missing = sorted(required.difference(raw.columns))
    if missing:
        raise ValueError(
            f"Observed KPI file is missing required columns: {', '.join(missing)}"
        )

    rows = raw[[
        "source_record_id", "network_name", "quarter", "zone_name",
        "jobs_total", "jobs_women", "jobs_youth", "validation_status",
        "validated", "data_quality_flags",
    ]].copy()
    rows = rows.rename(columns={
        "jobs_total": "reported_total_jobs",
        "jobs_women": "reported_women_jobs",
        "jobs_youth": "reported_young_people_jobs",
        "data_quality_flags": "source_data_quality_flags",
    })
    for column in (
        "reported_total_jobs", "reported_women_jobs", "reported_young_people_jobs"
    ):
        rows[column] = pd.to_numeric(rows[column], errors="coerce")

    validation = rows["validated"].astype("string").str.strip().str.lower()
    rows["validated"] = validation.map({"true": True, "false": False}).astype("boolean")
    rows["source_data_quality_flags"] = (
        rows["source_data_quality_flags"].fillna("").astype(str).replace("", "—")
    )

    check_flags: list[str] = []
    women_shares: list[float] = []
    young_shares: list[float] = []
    for record in rows.itertuples(index=False):
        record_total = record.reported_total_jobs
        women = record.reported_women_jobs
        young = record.reported_young_people_jobs
        flags: list[str] = []

        if pd.isna(record_total):
            flags.append("missing_total_jobs_denominator")
        elif record_total == 0:
            flags.append("zero_total_jobs_denominator")

        if pd.isna(women):
            flags.append("missing_women_count")
        elif pd.notna(record_total) and women > record_total:
            flags.append("women_count_exceeds_total")

        if pd.isna(young):
            flags.append("missing_young_people_count")
        elif pd.notna(record_total) and young > record_total:
            flags.append("young_people_count_exceeds_total")

        if pd.isna(record.validated):
            flags.append("validation_status_missing")
        elif not record.validated:
            flags.append("unvalidated_source")

        women_shares.append(
            float(women / record_total)
            if pd.notna(record_total) and record_total > 0 and pd.notna(women)
            else float("nan")
        )
        young_shares.append(
            float(young / record_total)
            if pd.notna(record_total) and record_total > 0 and pd.notna(young)
            else float("nan")
        )
        check_flags.append("; ".join(flags) if flags else "none")

    rows["women_share_of_reported_jobs"] = women_shares
    rows["young_people_share_of_reported_jobs"] = young_shares
    rows["row_check_flags"] = check_flags
    return rows


def load_employment_synthetic_data() -> dict[str, pd.DataFrame]:
    """Load the fixed, versioned synthetic employment and financing tables."""
    definitions = pd.read_csv(DATA_DIR / "outcome_definitions.csv")
    scenarios = pd.read_csv(DATA_DIR / "employment_synthetic_scenarios.csv")
    financing = pd.read_csv(DATA_DIR / "employment_synthetic_financing.csv")
    if not scenarios["outcome_id"].eq("paid_work_transition_12m").all():
        raise ValueError("Synthetic employment scenario rows must reference the active outcome definition.")
    for column in (
        "cohort_size", "with_intervention_followup_rate",
        "counterfactual_followup_rate",
        "with_intervention_rate_12m_respondents",
        "counterfactual_rate_12m_respondents",
    ):
        scenarios[column] = pd.to_numeric(scenarios[column], errors="raise")
    financing["amount_cop"] = pd.to_numeric(financing["amount_cop"], errors="raise")
    financing["price_year"] = pd.to_numeric(financing["price_year"], errors="raise").astype(int)
    return {
        "definitions": definitions,
        "scenarios": scenarios,
        "financing": financing,
    }


def load_job_quality_data() -> dict[str, pd.DataFrame]:
    """Load the synthetic quality-employment layer (dimensions, rates, anchors).

    These tables extend the paid-work outcome with job-quality dimensions
    (formality, social protection, earnings vs. minimum wage, hours, retention,
    safety, voice). All values are synthetic planning assumptions generated by
    build_job_quality_synthetic.py — not observed, not causal, not forecasts.
    The quality rates are conditional on being in paid work at 12 months and
    inherit the cohort and low/base/high cases from employment_synthetic_scenarios.csv.
    """
    dimensions = pd.read_csv(DATA_DIR / "job_quality_dimensions.csv")
    rates = pd.read_csv(DATA_DIR / "job_quality_rates.csv")
    anchors = pd.read_csv(DATA_DIR / "job_quality_anchors.csv")
    if not rates["outcome_id"].eq("quality_employment_12m").all():
        raise ValueError("Job-quality rate rows must reference quality_employment_12m.")
    rates["achieved_rate_in_work"] = pd.to_numeric(rates["achieved_rate_in_work"], errors="coerce")
    return {"dimensions": dimensions, "rates": rates, "anchors": anchors}


def synthetic_quality_summary(
    rates: pd.DataFrame,
    scenario_id: str,
    group_id: str,
) -> dict[str, object]:
    """Summarize quality-dimension achieved rates for one scenario and subgroup.

    Returns per-dimension achieved rates (among those in paid work), the
    all-dimensions composite rate, and the count in paid work. These are
    synthetic assumed rates, not measured subgroup differences; group quality
    gaps are invented planning values (anchor AN-07).
    """
    rows = rates[(rates["scenario_id"].eq(scenario_id)) & (rates["group_id"].eq(group_id))].copy()
    if rows.empty:
        raise ValueError(f"No job-quality rows for scenario={scenario_id!r} group={group_id!r}")
    per_dim = {
        r.dimension_id: float(r.achieved_rate_in_work)
        for r in rows.itertuples(index=False)
        if r.dimension_id != "quality_employment_all" and pd.notna(r.achieved_rate_in_work)
    }
    comp = rows[rows["dimension_id"].eq("quality_employment_all")]
    composite = float(comp["achieved_rate_in_work"].iloc[0]) if not comp.empty and pd.notna(comp["achieved_rate_in_work"].iloc[0]) else None
    n_in_work = int(rows["n_in_paid_work"].iloc[0])
    return {"scenario_id": scenario_id, "group_id": group_id,
            "per_dimension": per_dim, "composite": composite, "n_in_work": n_in_work}


def synthetic_employment_summary(
    scenarios: pd.DataFrame,
    scenario_id: str,
    group_id: str,
    with_followup_completion_rate: float,
    counterfactual_followup_completion_rate: float,
    with_rate_adjustment: float = 0.0,
    counterfactual_rate_adjustment: float = 0.0,
) -> dict[str, float]:
    """Summarize one fixed synthetic scenario and subgroup.

    Input transition rates describe follow-up respondents. The point scenario
    contrast assumes the same rates for participants with missing follow-up
    within each scenario arm; the returned bounds instead assign every missing
    outcome first to no transition and then to a transition, separately in
    each arm. These are assumption bounds, not confidence intervals or causal
    effects.
    """
    rows = scenarios[scenarios["scenario_id"].eq(scenario_id)].copy()
    if group_id == "women":
        rows = rows[rows["gender_group"].eq("women")]
    elif group_id == "young":
        rows = rows[rows["project_youth_group"].eq("young")]
    elif group_id == "women_young":
        rows = rows[
            rows["gender_group"].eq("women")
            & rows["project_youth_group"].eq("young")
        ]
    elif group_id in {"women_other", "other_young", "other_other"}:
        gender, youth = group_id.split("_", 1)
        rows = rows[
            rows["gender_group"].eq("women" if gender == "women" else "not_women")
            & rows["project_youth_group"].eq(
                "young" if youth == "young" else "not_young"
            )
        ]
    elif group_id != "all":
        raise ValueError(f"Unknown employment subgroup: {group_id}")
    if rows.empty:
        raise ValueError(f"No synthetic employment rows for scenario {scenario_id!r} and group {group_id!r}")

    cohort_sizes = rows["cohort_size"].astype(float)
    cohort_n = float(cohort_sizes.sum())
    q_with = min(max(float(with_followup_completion_rate), 0.0), 1.0)
    q_counterfactual = min(
        max(float(counterfactual_followup_completion_rate), 0.0), 1.0
    )
    with_rates = (
        rows["with_intervention_rate_12m_respondents"].astype(float)
        + float(with_rate_adjustment)
    ).clip(0.0, 1.0)
    counterfactual_rates = (
        rows["counterfactual_rate_12m_respondents"].astype(float)
        + float(counterfactual_rate_adjustment)
    ).clip(0.0, 1.0)

    with_rate = float((cohort_sizes * with_rates).sum() / cohort_n)
    counterfactual_rate = float((cohort_sizes * counterfactual_rates).sum() / cohort_n)
    with_lower = q_with * with_rate
    with_upper = with_lower + (1.0 - q_with)
    counterfactual_lower = q_counterfactual * counterfactual_rate
    counterfactual_upper = counterfactual_lower + (1.0 - q_counterfactual)
    difference = with_rate - counterfactual_rate
    difference_lower = with_lower - counterfactual_upper
    difference_upper = with_upper - counterfactual_lower

    return {
        "cohort_size": cohort_n,
        "with_followup_completion_rate": q_with,
        "counterfactual_followup_completion_rate": q_counterfactual,
        "with_followup_respondents": cohort_n * q_with,
        "counterfactual_followup_respondents": cohort_n * q_counterfactual,
        "with_followup_missing": cohort_n * (1.0 - q_with),
        "counterfactual_followup_missing": cohort_n * (1.0 - q_counterfactual),
        "with_intervention_rate_respondents": with_rate,
        "counterfactual_rate_respondents": counterfactual_rate,
        "with_intervention_outcomes_observed": cohort_n * q_with * with_rate,
        "counterfactual_outcomes_observed": cohort_n * q_counterfactual * counterfactual_rate,
        "scenario_difference_mar": difference,
        "scenario_difference_lower": difference_lower,
        "scenario_difference_upper": difference_upper,
        "scenario_difference_people_mar": cohort_n * difference,
        "scenario_difference_people_lower": cohort_n * difference_lower,
        "scenario_difference_people_upper": cohort_n * difference_upper,
    }


# ─── Employment spine ────────────────────────────────────────────────────────
# The decision object's primary outcome is paid_work_transition_12m. These
# functions read the replaceable synthetic cohort, cost ledger and effect table;
# they never turn a scenario contrast into a causal claim.

EMPLOYMENT_COHORT_FILE = "employment_cohort_synthetic.csv"
EMPLOYMENT_LEDGER_FILE = "employment_cost_ledger_synthetic.csv"
EMPLOYMENT_EFFECTS_FILE = "package_employment_effects.csv"
EMPLOYMENT_OUTCOME_ID = "paid_work_transition_12m"
EFFECT_CASES = ("low", "base", "high")


def load_employment_spine() -> dict[str, pd.DataFrame]:
    """Load and validate the three employment-spine tables plus packages.

    Validation is deliberately strict: a missing follow-up must not be coded
    as unemployed, and grant lines must reconcile exactly to package base cost.
    """
    cohort = pd.read_csv(DATA_DIR / EMPLOYMENT_COHORT_FILE)
    ledger = pd.read_csv(DATA_DIR / EMPLOYMENT_LEDGER_FILE)
    effects = pd.read_csv(DATA_DIR / EMPLOYMENT_EFFECTS_FILE)
    packages = pd.read_csv(DATA_DIR / "packages.csv")
    definitions = pd.read_csv(DATA_DIR / "outcome_definitions.csv")

    cohort_required = {
        "person_id", "cohort_id", "package_id", "zone", "baseline_date",
        "endline_date", "gender_group", "age_at_baseline", "project_youth_group",
        "in_paid_work_baseline", "baseline_work_status", "followup_completed",
        "in_paid_work_12m", "work_type_12m", "arm", "source", "provenance_class",
    }
    missing = sorted(cohort_required.difference(cohort.columns))
    if missing:
        raise ValueError(f"Employment cohort is missing columns: {', '.join(missing)}")
    if cohort["person_id"].duplicated().any():
        raise ValueError("Employment cohort person_id must be unique")
    if not cohort["in_paid_work_baseline"].eq(0).all():
        raise ValueError("Every cohort member must be out of paid work at baseline")
    completed = cohort["followup_completed"].eq(1)
    if cohort.loc[completed, "in_paid_work_12m"].isna().any():
        raise ValueError("Completed follow-ups must have a 12-month outcome")
    if cohort.loc[~completed, "in_paid_work_12m"].notna().any():
        raise ValueError("Missing follow-ups must not be coded as an outcome")
    if not set(cohort["arm"]).issubset({"supported", "comparison"}):
        raise ValueError("Cohort arm must be supported or comparison")

    for column in ("in_paid_work_12m", "formal_contract_12m", "social_security_12m", "retained_6m"):
        if column in cohort:
            cohort[column] = pd.to_numeric(cohort[column], errors="coerce").astype("Int64")
    cohort["followup_completed"] = pd.to_numeric(
        cohort["followup_completed"], errors="raise"
    ).astype(int)

    ledger_required = {
        "ledger_id", "package_id", "project_id", "zone", "line_id",
        "cost_category", "cost_type", "amount_cop", "currency", "price_year",
        "instrument", "recoverable", "repayment_amount_cop", "provenance_class",
    }
    missing = sorted(ledger_required.difference(ledger.columns))
    if missing:
        raise ValueError(f"Employment cost ledger is missing columns: {', '.join(missing)}")
    ledger["amount_cop"] = pd.to_numeric(ledger["amount_cop"], errors="raise").astype(int)
    ledger["repayment_amount_cop"] = pd.to_numeric(
        ledger["repayment_amount_cop"], errors="raise"
    ).astype(int)

    cost_columns = ("cost_low_cop", "cost_base_cop", "cost_high_cop")
    for column in cost_columns:
        packages[column] = pd.to_numeric(packages[column], errors="raise").astype(int)
    packages["delivery_coverage"] = (
        packages["delivery_coverage"].astype(str).str.lower().eq("true")
    )
    packages["zones_list"] = packages["zones"].fillna("").apply(
        lambda value: [zone.strip() for zone in str(value).split(";") if zone.strip()]
    )
    grant = ledger[ledger["cost_type"].eq("grant")].groupby("package_id")["amount_cop"].sum()
    expected = packages.set_index("package_id")["cost_base_cop"]
    mismatched = {
        package_id: (int(grant.get(package_id, 0)), int(expected[package_id]))
        for package_id in expected.index
        if int(grant.get(package_id, 0)) != int(expected[package_id])
    }
    if mismatched:
        raise ValueError(f"Ledger grant lines do not reconcile to packages: {mismatched}")

    if not set(effects["case"]).issubset(set(EFFECT_CASES)):
        raise ValueError("Effect table cases must be low, base and high")
    effects["effect_pp"] = pd.to_numeric(effects["effect_pp"], errors="raise")
    effects["n_supported"] = pd.to_numeric(effects["n_supported"], errors="raise").astype(int)
    effects["n_comparison"] = pd.to_numeric(
        effects["n_comparison"], errors="raise"
    ).astype(int)

    definitions = definitions[definitions["outcome_id"].eq(EMPLOYMENT_OUTCOME_ID)]
    if definitions.empty:
        raise ValueError(f"outcome_definitions.csv has no {EMPLOYMENT_OUTCOME_ID} row")

    return {
        "cohort": cohort,
        "ledger": ledger,
        "effects": effects,
        "packages": packages,
        "definition": definitions,
    }


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (not a causal bound)."""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denominator = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denominator
    half = (
        z
        * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
        / denominator
    )
    return (max(0.0, centre - half), min(1.0, centre + half))


def _newcombe_difference(
    k1: int, n1: int, k2: int, n2: int, z: float = 1.96
) -> tuple[float, float]:
    """Newcombe hybrid-score interval for p1 - p2, in proportion units."""
    if n1 <= 0 or n2 <= 0:
        return (float("nan"), float("nan"))
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson_interval(k1, n1, z)
    l2, u2 = wilson_interval(k2, n2, z)
    difference = p1 - p2
    lower = difference - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = difference + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return (lower, upper)


def cohort_transition_summary(cohort: pd.DataFrame) -> pd.DataFrame:
    """Per-package 12-month paid-work transition rates and Wilson bounds.

    The denominator is assigned cohort members; the rate denominator is
    completed follow-ups. Missing follow-up is reported, never imputed.
    """
    rows: list[dict[str, Any]] = []
    for package_id, group in cohort.groupby("package_id", sort=True):
        assigned = len(group)
        followup = group[group["followup_completed"].eq(1)]
        n_followup = len(followup)
        transitions = int(followup["in_paid_work_12m"].fillna(0).sum())
        rate = transitions / n_followup if n_followup else float("nan")
        low, high = wilson_interval(transitions, n_followup)
        rows.append({
            "package_id": package_id,
            "arm": str(group["arm"].iloc[0]),
            "n_assigned": assigned,
            "n_followup": n_followup,
            "n_missing": assigned - n_followup,
            "followup_completion": n_followup / assigned if assigned else float("nan"),
            "n_transitions": transitions,
            "transition_rate": rate,
            "wilson_low": low,
            "wilson_high": high,
        })
    return pd.DataFrame(rows)


def package_effect_estimates(cohort: pd.DataFrame) -> pd.DataFrame:
    """Supported-minus-comparison transition contrast by package.

    This is a difference of proportions in a synthetic, non-randomised cohort.
    The interval describes sampling-style uncertainty only; it does not identify
    a causal effect.
    """
    comparison = cohort[
        cohort["arm"].eq("comparison") & cohort["followup_completed"].eq(1)
    ]
    n_comparison = len(comparison)
    k_comparison = int(comparison["in_paid_work_12m"].fillna(0).sum())
    comparison_rate = k_comparison / n_comparison if n_comparison else float("nan")

    rows: list[dict[str, Any]] = []
    supported = cohort[
        cohort["arm"].eq("supported") & cohort["followup_completed"].eq(1)
    ]
    for package_id, group in supported.groupby("package_id", sort=True):
        n_supported = len(group)
        k_supported = int(group["in_paid_work_12m"].fillna(0).sum())
        supported_rate = k_supported / n_supported if n_supported else float("nan")
        difference = supported_rate - comparison_rate
        low, high = _newcombe_difference(
            k_supported, n_supported, k_comparison, n_comparison
        )
        rows.append({
            "package_id": package_id,
            "n_supported_assigned": int(
                cohort[cohort["package_id"].eq(package_id)].shape[0]
            ),
            "n_supported_followup": n_supported,
            "n_supported_transitions": k_supported,
            "supported_rate": supported_rate,
            "n_comparison_followup": n_comparison,
            "n_comparison_transitions": k_comparison,
            "comparison_rate": comparison_rate,
            "effect_pp": 100.0 * difference,
            "effect_pp_low": 100.0 * low,
            "effect_pp_high": 100.0 * high,
            "method": "diff_in_proportions",
        })
    return pd.DataFrame(rows)


def package_cost_components(
    data: dict[str, pd.DataFrame], package_ids: list[str], cost_case: str = "base"
) -> dict[str, float]:
    """Separate grant, unrecovered investment, in-kind value and participant hours."""
    case = COST_CASES.get(cost_case, cost_case.lower())
    cost_column = f"cost_{case}_cop"
    if cost_column not in data["packages"].columns:
        raise ValueError(f"Unknown cost case: {cost_case}")
    packages = data["packages"]
    selected = packages[packages["package_id"].isin(package_ids)]
    grant = float(selected[cost_column].sum())

    ledger = data["ledger"]
    selected_ledger = ledger[ledger["package_id"].isin(package_ids)]
    investments = selected_ledger[selected_ledger["cost_type"].eq("investment")]
    unrecovered = float(
        (investments["amount_cop"] - investments["repayment_amount_cop"]).clip(lower=0).sum()
    )
    in_kind = selected_ledger[selected_ledger["cost_type"].eq("in_kind")]
    participant_time = selected_ledger[selected_ledger["cost_type"].eq("participant_time")]
    return {
        "grant_cop": grant,
        "unrecovered_investment_cop": unrecovered,
        "net_resource_cost_cop": grant + unrecovered,
        "in_kind_value_cop": float(in_kind["resource_value_cop"].sum())
        if "resource_value_cop" in in_kind
        else 0.0,
        "participant_hours": float(participant_time["quantity"].sum()),
    }


def employment_portfolio_metrics(
    data: dict[str, pd.DataFrame],
    package_ids: list[str],
    effect_case: str = "base",
    cost_case: str = "base",
) -> dict[str, float]:
    """Incremental 12-month transitions and cost for one package set.

    The base effect is a cohort contrast. Low/high are stress cases. No
    probability, ROI, or causal effect is attached.
    """
    case = str(effect_case).lower()
    if case not in EFFECT_CASES:
        raise ValueError(f"Unknown effect case: {effect_case}")
    effects = data["effects"]
    selected = effects[
        effects["package_id"].isin(package_ids) & effects["case"].eq(case)
    ]
    incremental = float(
        (selected["n_supported"].astype(float) * selected["effect_pp"] / 100.0).sum()
    )
    n_supported = int(selected["n_supported"].sum())
    costs = package_cost_components(data, package_ids, cost_case)
    weighted_effect = (
        100.0 * incremental / n_supported if n_supported > 0 else float("nan")
    )
    net_cost = costs["net_resource_cost_cop"]
    grant = costs["grant_cop"]
    return {
        "package_ids": ";".join(package_ids),
        "n_packages": len(package_ids),
        "n_supported": n_supported,
        "incremental_transitions": incremental,
        "weighted_effect_pp": weighted_effect,
        "grant_cop": grant,
        "unrecovered_investment_cop": costs["unrecovered_investment_cop"],
        "net_resource_cost_cop": net_cost,
        "in_kind_value_cop": costs["in_kind_value_cop"],
        "participant_hours": costs["participant_hours"],
        "cost_per_transition_cop": net_cost / incremental if incremental > 0 else float("nan"),
        "grant_per_transition_cop": grant / incremental if incremental > 0 else float("nan"),
    }


def enumerate_employment_portfolios(
    data: dict[str, pd.DataFrame],
    budget_cop: int,
    cost_case: str = "base",
    min_delivery_zones: int = 0,
    mutually_exclusive_groups: list[list[str]] | None = None,
) -> pd.DataFrame:
    """Enumerate package sets on paid-work transitions and grant cash.

    Feasibility uses grant cash (what the funder pays). Net resource cost is
    displayed separately because unrecovered partner investment is not a grant.
    The maximin column is the minimum incremental-transition count across the
    low/base/high effect cases; no probabilities are assigned.
    """
    packages = data["packages"]
    package_ids = packages["package_id"].tolist()
    cost_column = f"cost_{COST_CASES.get(cost_case, cost_case.lower())}_cop"
    package_cost = packages.set_index("package_id")[cost_column].astype(int).to_dict()
    results: list[dict[str, Any]] = []

    for size in range(len(package_ids) + 1):
        for chosen in combinations(package_ids, size):
            chosen_ids = list(chosen)
            if any(len(set(chosen_ids).intersection(group)) > 1 for group in (mutually_exclusive_groups or [])):
                continue
            grant = sum(package_cost[item] for item in chosen_ids)
            zones = portfolio_zones(data, chosen_ids)
            if grant > int(budget_cop) or len(zones) < int(min_delivery_zones):
                continue
            metrics = {
                case: employment_portfolio_metrics(data, chosen_ids, case, cost_case)
                for case in EFFECT_CASES
            }
            base = metrics["base"]
            results.append({
                "package_ids": ";".join(chosen_ids),
                "portfolio": " + ".join(chosen_ids) if chosen_ids else "BAU / no new package",
                "cash_cop": grant,
                "grant_cop": grant,
                "net_resource_cost_cop": base["net_resource_cost_cop"],
                "unrecovered_investment_cop": base["unrecovered_investment_cop"],
                "n_supported": base["n_supported"],
                "incremental_transitions_base": metrics["base"]["incremental_transitions"],
                "incremental_transitions_low": metrics["low"]["incremental_transitions"],
                "incremental_transitions_high": metrics["high"]["incremental_transitions"],
                "maximin_transitions": min(
                    metrics["low"]["incremental_transitions"],
                    metrics["base"]["incremental_transitions"],
                    metrics["high"]["incremental_transitions"],
                ),
                "weighted_effect_pp_base": base["weighted_effect_pp"],
                "cost_per_transition_cop": base["cost_per_transition_cop"],
                "grant_per_transition_cop": base["grant_per_transition_cop"],
                "delivery_zones": ", ".join(zones) if zones else "—",
                "n_delivery_zones": len(zones),
                "includes_measurement": "M1" in chosen_ids,
            })
    result = pd.DataFrame(results)
    if result.empty:
        return result
    return result.sort_values(
        ["incremental_transitions_base", "grant_cop", "portfolio"],
        ascending=[False, True, True],
        kind="stable",
    ).reset_index(drop=True)


def package_employment_table(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One committee-readable row per package, employment-first."""
    packages = data["packages"].copy()
    summary = cohort_transition_summary(data["cohort"])
    estimates = package_effect_estimates(data["cohort"])
    effects = data["effects"]
    base = effects[effects["case"].eq("base")].set_index("package_id")
    low = effects[effects["case"].eq("low")].set_index("package_id")
    high = effects[effects["case"].eq("high")].set_index("package_id")

    rows: list[dict[str, Any]] = []
    for package in packages.itertuples(index=False):
        package_id = package.package_id
        row_summary = summary[summary["package_id"].eq(package_id)]
        summary_row = row_summary.iloc[0] if not row_summary.empty else None
        estimate = estimates[estimates["package_id"].eq(package_id)]
        effect_base = float(base.loc[package_id, "effect_pp"]) if package_id in base.index else 0.0
        effect_low = float(low.loc[package_id, "effect_pp"]) if package_id in low.index else 0.0
        effect_high = float(high.loc[package_id, "effect_pp"]) if package_id in high.index else 0.0
        costs = package_cost_components(data, [package_id])
        incremental = float(
            (base.loc[package_id, "n_supported"] * effect_base / 100.0)
            if package_id in base.index else 0.0
        )
        rows.append({
            "package_id": package_id,
            "package_name": package.package_name,
            "n_assigned": int(summary_row["n_assigned"]) if summary_row is not None else 0,
            "n_followup": int(summary_row["n_followup"]) if summary_row is not None else 0,
            "followup_completion": (
                float(summary_row["followup_completion"])
                if summary_row is not None else float("nan")
            ),
            "transition_rate": (
                float(summary_row["transition_rate"])
                if summary_row is not None else float("nan")
            ),
            "wilson_low": (
                float(summary_row["wilson_low"])
                if summary_row is not None else float("nan")
            ),
            "wilson_high": (
                float(summary_row["wilson_high"])
                if summary_row is not None else float("nan")
            ),
            "comparison_rate": (
                float(estimate["comparison_rate"].iloc[0])
                if not estimate.empty else float("nan")
            ),
            "effect_pp_base": effect_base,
            "effect_pp_low": effect_low,
            "effect_pp_high": effect_high,
            "effect_ci_low": float(estimate["effect_pp_low"].iloc[0]) if not estimate.empty else float("nan"),
            "effect_ci_high": float(estimate["effect_pp_high"].iloc[0]) if not estimate.empty else float("nan"),
            "incremental_transitions": incremental,
            "grant_cop": costs["grant_cop"],
            "net_resource_cost_cop": costs["net_resource_cost_cop"],
            "cost_per_transition_cop": (
                costs["net_resource_cost_cop"] / incremental if incremental > 0 else float("nan")
            ),
            "delivery_coverage": str(package.delivery_coverage).lower() == "true",
            "zones": package.zones,
            "provenance_class": package.provenance_class,
            "causal_status": "scenario_contrast_not_causal_effect",
        })
    return pd.DataFrame(rows)


def selected_cost_lines(
    data: dict[str, pd.DataFrame], package_ids: list[str], cost_case: str
) -> pd.DataFrame:
    """Return cash ledger lines scaled to a package low/base/high case.

    Ranges are package-level synthetic ranges distributed proportionally over
    base ledger lines. The final cash line absorbs rounding so each package's
    selected lines reconcile exactly to the package total.
    """
    case = COST_CASES.get(cost_case, cost_case.lower())
    amount_column = f"cost_{case}_cop"
    if amount_column not in data["packages"].columns:
        raise ValueError(f"Unknown cost case: {cost_case}")
    lines = data["cost_lines"].copy()
    lines = lines[
        lines["package_id"].isin(package_ids)
        & lines["cost_type"].isin(["cash_direct", "cash_admin"])
    ].copy()
    if lines.empty:
        lines["selected_cash_cop"] = pd.Series(dtype="int64")
        return lines

    packages = data["packages"].set_index("package_id")
    amounts: dict[str, int] = {}
    for package_id, group in lines.groupby("package_id", sort=False):
        package = packages.loc[package_id]
        base_total = int(package["cost_base_cop"])
        target_total = int(package[amount_column])
        scale = target_total / base_total if base_total else 1.0
        scaled = [int(round(int(value) * scale)) for value in group["amount_base_cop"]]
        if scaled:
            scaled[-1] += target_total - sum(scaled)
        amounts.update(dict(zip(group.index.astype(str), scaled)))
    lines["selected_cash_cop"] = [amounts[str(index)] for index in lines.index]
    return lines


def selected_consequences(
    data: dict[str, pd.DataFrame],
    package_ids: list[str],
    consequence_case: str,
    scenario_id: str,
) -> pd.DataFrame:
    """Get synthetic scenario quantities for selected packages."""
    case = consequence_case.lower()
    if case not in {"low", "base", "high"}:
        raise ValueError(f"Unknown consequence case: {consequence_case}")
    rows = data["consequences"]
    rows = rows[rows["package_id"].isin(package_ids)].copy()
    multipliers = data["scenario_multipliers"]
    multipliers = multipliers[multipliers["scenario_id"].eq(scenario_id)]
    rows = rows.merge(
        multipliers[["package_id", "indicator_id", "multiplier"]],
        on=["package_id", "indicator_id"],
        how="left",
    )
    rows["multiplier"] = rows["multiplier"].fillna(1.0)
    rows["scenario_value"] = rows[case] * rows["multiplier"]
    return rows


def aggregate_consequences(rows: pd.DataFrame) -> dict[str, float]:
    """Sum the illustrative quantities, retaining decimal scenario averages."""
    values = {indicator_id: 0.0 for indicator_id in INDICATORS}
    if not rows.empty:
        totals = rows.groupby("indicator_id")["scenario_value"].sum()
        values.update({key: float(value) for key, value in totals.items()})
    return values


def portfolio_zones(data: dict[str, pd.DataFrame], package_ids: list[str]) -> list[str]:
    """Count only delivery-package zones; measurement coverage is not delivery."""
    packages = data["packages"]
    packages = packages[
        packages["package_id"].isin(package_ids) & packages["delivery_coverage"]
    ]
    zones = {zone for items in packages["zones_list"] for zone in items}
    return sorted(zones)


def demo_preference_index(
    consequences: dict[str, float], weights: dict[str, float]
) -> float:
    """Compute a preference-only demonstration index, never an impact measure."""
    total_weight = sum(max(float(value), 0.0) for value in weights.values())
    if total_weight <= 0:
        return 0.0
    score = 0.0
    for indicator_id, spec in INDICATORS.items():
        weight = max(float(weights.get(indicator_id, 0.0)), 0.0) / total_weight
        score += weight * consequences.get(indicator_id, 0.0) / spec["normalizer"]
    return score


def enumerate_demo_portfolios(
    data: dict[str, pd.DataFrame],
    budget_cop: int,
    cost_case: str,
    consequence_case: str,
    scenario_id: str,
    weights: dict[str, float],
    min_delivery_zones: int = 0,
) -> pd.DataFrame:
    """Enumerate synthetic package sets for a user-requested what-if view.

    This function does not optimize real packages or recommend an investment.
    It makes no probability statements and has no access to future information.
    """
    packages = data["packages"]
    package_ids = packages["package_id"].tolist()
    cost_col = f"cost_{COST_CASES.get(cost_case, cost_case.lower())}_cop"
    outcome_rows = selected_consequences(
        data, package_ids, consequence_case, scenario_id
    )
    per_package = {
        package_id: aggregate_consequences(
            outcome_rows[outcome_rows["package_id"].eq(package_id)]
        )
        for package_id in package_ids
    }
    package_index = packages.set_index("package_id")
    results: list[dict[str, Any]] = []
    for size in range(len(package_ids) + 1):
        for chosen in combinations(package_ids, size):
            chosen_ids = list(chosen)
            cost = sum(int(package_index.loc[item, cost_col]) for item in chosen_ids)
            zones = portfolio_zones(data, chosen_ids)
            if cost > int(budget_cop) or len(zones) < int(min_delivery_zones):
                continue
            metrics = {
                indicator_id: sum(per_package[item][indicator_id] for item in chosen_ids)
                for indicator_id in INDICATORS
            }
            result: dict[str, Any] = {
                "package_ids": ";".join(chosen_ids),
                "portfolio": " + ".join(chosen_ids) if chosen_ids else "BAU / no new package",
                "cash_cop": cost,
                "delivery_zones": ", ".join(zones) if zones else "—",
                "n_delivery_zones": len(zones),
                **metrics,
                "demo_preference_index": demo_preference_index(metrics, weights),
            }
            results.append(result)
    result_frame = pd.DataFrame(results)
    if result_frame.empty:
        return result_frame
    return result_frame.sort_values(
        ["demo_preference_index", "cash_cop", "portfolio"],
        ascending=[False, True, True],
        kind="stable",
    ).reset_index(drop=True)


def pareto_package_ids(
    data: dict[str, pd.DataFrame],
    cost_case: str,
    consequence_case: str,
    scenario_id: str,
) -> set[str]:
    """Return packages not dominated on cash cost and all three demo quantities."""
    packages = data["packages"].copy()
    cost_col = f"cost_{COST_CASES.get(cost_case, cost_case.lower())}_cop"
    outcomes = selected_consequences(
        data, packages["package_id"].tolist(), consequence_case, scenario_id
    )
    totals = outcomes.pivot_table(
        index="package_id", columns="indicator_id", values="scenario_value",
        aggfunc="sum", fill_value=0,
    )
    for indicator_id in INDICATORS:
        if indicator_id not in totals:
            totals[indicator_id] = 0.0
    packages = packages.set_index("package_id").join(totals).fillna(0)
    metrics = list(INDICATORS)
    frontier: set[str] = set()
    for candidate_id, candidate in packages.iterrows():
        dominated = False
        for other_id, other in packages.iterrows():
            if other_id == candidate_id:
                continue
            no_worse_cost = int(other[cost_col]) <= int(candidate[cost_col])
            no_worse_outcomes = all(
                float(other[metric]) >= float(candidate[metric]) for metric in metrics
            )
            strictly_better = int(other[cost_col]) < int(candidate[cost_col]) or any(
                float(other[metric]) > float(candidate[metric]) for metric in metrics
            )
            if no_worse_cost and no_worse_outcomes and strictly_better:
                dominated = True
                break
        if not dominated:
            frontier.add(candidate_id)
    return frontier


def quarterly_cash_flow(
    data: dict[str, pd.DataFrame], package_ids: list[str], cost_case: str
) -> pd.DataFrame:
    """Apply synthetic timing profiles to selected cash costs."""
    lines = selected_cost_lines(data, package_ids, cost_case)
    if lines.empty:
        return pd.DataFrame(columns=["quarter", "package_id", "cash_cop"])
    totals = lines.groupby(["package_id", "timing_profile"], as_index=False)[
        "selected_cash_cop"
    ].sum()
    flows = totals.merge(data["cash_flow_profiles"], on="timing_profile", how="left")
    flows["cash_cop"] = flows["selected_cash_cop"] * flows["share"]
    return flows.groupby(["quarter", "package_id"], as_index=False)["cash_cop"].sum()


def resource_summary(
    data: dict[str, pd.DataFrame], package_ids: list[str]
) -> dict[str, float]:
    """Return priced in-kind resources and unpriced participant hours separately."""
    lines = data["cost_lines"]
    lines = lines[lines["package_id"].isin(package_ids)]
    in_kind = lines[lines["cost_type"].eq("in_kind")]
    participant_time = lines[lines["cost_type"].eq("participant_time")]
    return {
        "priced_in_kind_cop": float(in_kind["resource_value_cop"].sum()),
        "participant_hours_unpriced": float(participant_time["quantity"].sum()),
    }
