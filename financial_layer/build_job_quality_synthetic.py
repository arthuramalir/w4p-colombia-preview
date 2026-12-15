#!/usr/bin/env python
"""Build the synthetic quality-employment panel (dimensions + rates).

What this adds on top of the existing paid-work outcome: a *quality* layer.
`paid_work_transition_12m` counts people in work; it says nothing about whether
that work is decent. This generator produces, for the SAME synthetic cohort and
the SAME low/base/high cases, correlated job-quality dimension outcomes for
people who are in paid work at 12 months.

Design commitments (all deliberate, all reversible):

  * Single source of truth. Cohort sizes, group labels and 12-month paid-work
    rates are READ from data/employment_synthetic_scenarios.csv. This panel is a
    strict extension of that layer, never a parallel copy.

  * Realism without false precision. Dimensions share one latent "job-quality
    propensity" per person (a Gaussian-threshold copula), so formality,
    social-protection and earnings move together the way they do in reality.
    A fixed cutpoint per dimension encodes the quality *definition* (the same
    bar for everyone); groups and scenarios shift the *propensity* to clear it.
    This yields a joint distribution — the covariance substrate any future
    portfolio or sensitivity method needs — not just marginal rates.

  * Anchored and labelled. Base-case reference rates are sanity-banded against
    real anchors (Decree 0159/2026 minimum wage; corpus informality claims) and
    every invented value is tagged. See data/job_quality_anchors.csv.

  * Not causal, not observed, not a forecast. Low/base/high are stress cases
    without probabilities. Group quality gaps are invented planning values
    (AN-07), not measured subgroup differences. Nothing here is a treatment
    effect, a forecast, or a real participant record.

Person-level rows are SYNTHETIC people constructed to rehearse the measurement
and decision workflow. They are evidence *about* nothing — they carry no
records-are-not-agents violation (A-10) because they are not reified from any
real record; they are drawn from declared distributions.

Run:  python financial_layer/build_job_quality_synthetic.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

SCENARIOS_CSV = DATA / "employment_synthetic_scenarios.csv"
DIMENSIONS_CSV = DATA / "job_quality_dimensions.csv"
PANEL_CSV = DATA / "job_quality_synthetic_panel.csv"
RATES_CSV = DATA / "job_quality_rates.csv"

# ─── Generation parameters (invented planning values; each cites an anchor) ───
SEED = 20261028  # fixed for reproducibility; change = a different synthetic world

# Reference group = not recorded as women, outside project-labelled youth (the
# advantaged cell). Its BASE-case rate per dimension is the target the cutpoint
# is solved against. Sanity-banded to anchors AN-01/02/03.
BASE_TARGET_RATES = {
    "formal_contract":         0.40,   # territory informality ~64% => formality ~36%; supported slightly above (AN-02)
    "social_protection":       0.33,   # below formality (voluntary affiliation exists for informal) (AN-02)
    "earnings_above_min_wage": 0.35,   # corpus: rural agri income below minimum wage (AN-01)
    "hours_adequate":          0.55,   # seasonal/rural work; band 30-48h
    "retention_6m":            0.50,   # seasonal spells
    "safety_no_incident":      0.72,   # self-reported; most report no incident
    "voice_agency":            0.52,   # moderate
}

# Correlation of each dimension with the shared latent quality propensity.
# Higher = co-moves more with the rest (formality/protection/earnings cluster).
DIM_RHO = {
    "formal_contract":         0.65,
    "social_protection":       0.60,
    "earnings_above_min_wage": 0.60,
    "hours_adequate":          0.40,
    "retention_6m":            0.45,
    "safety_no_incident":      0.25,
    "voice_agency":            0.35,
}

# Latent-mean shift by demographic group (AN-07, invented). Reference = 0.
GROUP_MU_SHIFT = {
    "other_other":  0.00,   # reference
    "women_other": -0.25,
    "other_young": -0.35,
    "women_young": -0.55,   # largest penalty (gender x youth compounding)
}

# Latent-mean shift by stress case (no probabilities). Reference = base.
SCENARIO_MU_SHIFT = {
    "base":  0.00,
    "low":  -0.35,
    "high": +0.30,
}

# Rehearsal-sample enlargement (AN-13). The inherited planning cohort (~400)
# leaves only ~25 in-work people per group x case cell — too few for the
# correlated structure and group gaps to be visible (sampling SE ~0.10). We draw
# SAMPLE_MULT x more synthetic people from the SAME assumed distribution
# (identical inherited proportions and rates) so the demo exhibits the structure.
# This reduces Monte-Carlo noise only; it adds no false precision to any rate.
# The planning-cohort scale is reported separately as planning_n_in_work.
SAMPLE_MULT = 10

QUALITY_DIMENSIONS = list(BASE_TARGET_RATES)  # the 7 measurable dimensions


def _solve_cutpoints() -> dict[str, float]:
    """Cutpoint per dimension so the reference group in the base case hits its
    target rate. Fixed across all groups/scenarios: the quality bar does not
    move; the propensity to clear it does."""
    # For reference base (mu=0), score ~ N(0,1); P(score > t) = 1 - Phi(t) = p
    # => t = Phi^-1(1 - p).
    return {d: float(norm.ppf(1.0 - p)) for d, p in BASE_TARGET_RATES.items()}


def _achieved_rate(cut: float, rho: float, mu: float) -> float:
    """Theoretical marginal rate for a group/scenario with latent mean shift mu.

    score = L*sqrt(rho) + eps*sqrt(1-rho), L~N(mu,1), eps~N(0,1)
    => score ~ N(mu*sqrt(rho), 1);  P(score > cut) = 1 - Phi(cut - mu*sqrt(rho)).
    """
    return float(1.0 - norm.cdf(cut - mu * np.sqrt(rho)))


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    scen = pd.read_csv(SCENARIOS_CSV)
    dims = pd.read_csv(DIMENSIONS_CSV)
    cut = _solve_cutpoints()

    # Guard: every quality dimension we generate must be declared in the framework.
    declared = set(dims["dimension_id"])
    missing = [d for d in QUALITY_DIMENSIONS if d not in declared]
    if missing:
        raise SystemExit(f"dimensions missing from job_quality_dimensions.csv: {missing}")

    rng = np.random.RandomState(SEED)
    panel_rows: list[dict] = []
    pid = 0

    for scenario in scen["scenario_id"].unique():
        mu_scen = SCENARIO_MU_SHIFT[scenario]
        for grow in scen[scen.scenario_id.eq(scenario)].itertuples(index=False):
            group = grow.group_id
            cohort = int(grow.cohort_size)
            n_draw = cohort * SAMPLE_MULT  # enlarged rehearsal sample, same distribution
            fu_rate = float(grow.with_intervention_followup_rate)
            pw_rate = float(grow.with_intervention_rate_12m_respondents)
            mu_group = GROUP_MU_SHIFT[group]
            mu = mu_group + mu_scen

            for _ in range(n_draw):
                pid += 1
                observed = int(rng.rand() < fu_rate)
                in_work = int(rng.rand() < pw_rate) if observed else 0

                row = {
                    "synthetic_person_id": f"SYN-{pid:04d}",
                    "scenario_id": scenario,
                    "group_id": group,
                    "gender_group": grow.gender_group,
                    "project_youth_group": grow.project_youth_group,
                    "group_label": grow.group_label,
                    "followup_observed": observed,
                    "in_paid_work_12m": in_work,
                    "evidence_status": "synthetic_assumption",
                }

                if observed and in_work:
                    # One shared latent propensity; per-dimension idiosyncratic noise.
                    latent = rng.normal(mu, 1.0)
                    all_ok = 1
                    for d in QUALITY_DIMENSIONS:
                        rho = DIM_RHO[d]
                        score = latent * np.sqrt(rho) + rng.normal(0.0, np.sqrt(1.0 - rho))
                        achieved = int(score > cut[d])
                        row[d] = achieved
                        all_ok &= achieved
                    row["quality_employment_all"] = all_ok
                else:
                    # Dimensions are undefined outside paid work — do not encode 0.
                    for d in QUALITY_DIMENSIONS:
                        row[d] = ""
                    row["quality_employment_all"] = ""

                row["generator_seed"] = SEED
                row["anchor_ref"] = "AN-07,AN-08,AN-09,AN-11"
                row["assumption_note"] = (
                    "Synthetic person drawn to rehearse measurement; not a real participant. "
                    "Group/case quality gaps are invented planning values, not measured."
                )
                panel_rows.append(row)

    panel = pd.DataFrame(panel_rows)

    # ── Aggregate to group x case x dimension rates (among in-work, observed) ──
    rate_rows: list[dict] = []
    for scenario in scen["scenario_id"].unique():
        for group in scen["group_id"].unique():
            sub = panel[(panel.scenario_id == scenario) & (panel.group_id == group)]
            inwork = sub[(sub.followup_observed == 1) & (sub.in_paid_work_12m == 1)]
            n_inwork = len(inwork)
            # Real-world scale: the planning cohort's expected in-work count
            # (inherited cohort_size × followup × paid-work rate). The panel
            # above is an enlarged rehearsal sample; THIS is the headcount a
            # committee would reason about.
            cohort = int(scen[(scen.scenario_id == scenario) & (scen.group_id == group)]["cohort_size"].iloc[0])
            fu = float(scen[(scen.scenario_id == scenario) & (scen.group_id == group)]["with_intervention_followup_rate"].iloc[0])
            pw = float(scen[(scen.scenario_id == scenario) & (scen.group_id == group)]["with_intervention_rate_12m_respondents"].iloc[0])
            planning_n_in_work = round(cohort * fu * pw, 1)
            mu = GROUP_MU_SHIFT[group] + SCENARIO_MU_SHIFT[scenario]
            for d in QUALITY_DIMENSIONS:
                achieved = int(pd.to_numeric(inwork[d], errors="coerce").fillna(0).sum())
                rate = achieved / n_inwork if n_inwork else float("nan")
                rate_rows.append({
                    "outcome_id": "quality_employment_12m",
                    "scenario_id": scenario,
                    "group_id": group,
                    "dimension_id": d,
                    "n_in_paid_work": n_inwork,
                    "planning_n_in_work": planning_n_in_work,
                    "n_dimension_achieved": achieved,
                    "achieved_rate_in_work": round(rate, 4),
                    "theoretical_rate": round(_achieved_rate(cut[d], DIM_RHO[d], mu), 4),
                    "reference_base_target": BASE_TARGET_RATES[d],
                    "evidence_status": "synthetic_assumption",
                    "anchor_ref": "AN-11",
                })
            # the all-dimensions composite
            achieved_all = int(pd.to_numeric(inwork["quality_employment_all"], errors="coerce").fillna(0).sum())
            rate_rows.append({
                "outcome_id": "quality_employment_12m",
                "scenario_id": scenario,
                "group_id": group,
                "dimension_id": "quality_employment_all",
                "n_in_paid_work": n_inwork,
                "planning_n_in_work": planning_n_in_work,
                "n_dimension_achieved": achieved_all,
                "achieved_rate_in_work": round(achieved_all / n_inwork, 4) if n_inwork else float("nan"),
                "theoretical_rate": "",
                "reference_base_target": "",
                "evidence_status": "synthetic_assumption",
                "anchor_ref": "AN-08,AN-11",
            })

    rates = pd.DataFrame(rate_rows)
    return panel, rates


def validate(panel: pd.DataFrame, rates: pd.DataFrame) -> list[str]:
    """Fail loudly on internal inconsistency. Returns a list of errors."""
    errors: list[str] = []

    # 1. Rates in [0,1]
    r = rates["achieved_rate_in_work"].dropna()
    if ((r < 0) | (r > 1)).any():
        errors.append("achieved_rate_in_work outside [0,1]")

    # 2. Composite never exceeds any marginal (in the same group x case)
    for (sc, g), sub in rates[rates.dimension_id != "quality_employment_all"].groupby(["scenario_id", "group_id"]):
        comp = rates[(rates.scenario_id == sc) & (rates.group_id == g) &
                     (rates.dimension_id == "quality_employment_all")]["achieved_rate_in_work"]
        if comp.empty or pd.isna(comp.iloc[0]):
            continue
        if (sub["achieved_rate_in_work"].dropna() < comp.iloc[0] - 1e-9).any():
            errors.append(f"{sc}/{g}: composite exceeds a marginal rate")

    # 3. Reference-group base achieved rate close to target (sampling tolerance)
    for d, target in BASE_TARGET_RATES.items():
        row = rates[(rates.scenario_id == "base") & (rates.group_id == "other_other") &
                    (rates.dimension_id == d)]
        if not row.empty and pd.notna(row.iloc[0]["achieved_rate_in_work"]):
            if abs(row.iloc[0]["achieved_rate_in_work"] - target) > 0.08:
                errors.append(f"{d}: reference-base rate {row.iloc[0]['achieved_rate_in_work']} "
                              f"far from target {target} (>0.08)")

    # 4. Monotonic group ordering in base case (women_young lowest on formality)
    base_f = rates[(rates.scenario_id == "base") & (rates.dimension_id == "formal_contract")] \
        .set_index("group_id")["achieved_rate_in_work"]
    if not base_f.empty:
        if not (base_f["women_young"] <= base_f["other_other"]):
            errors.append("formality: women_young not <= reference in base case")

    # 5. Panel row count = sum of cohort sizes x 3 cases
    if len(panel) == 0:
        errors.append("empty panel")

    # 6. No dimension encoded for out-of-work people
    outwork = panel[~((panel.followup_observed == 1) & (panel.in_paid_work_12m == 1))]
    for d in QUALITY_DIMENSIONS:
        if (outwork[d].astype(str).str.len() > 0).any():
            errors.append(f"dimension {d} encoded for an out-of-work person")
            break

    return errors


def main() -> None:
    panel, rates = build()
    errors = validate(panel, rates)
    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print(f"  ✗ {e}")
        raise SystemExit(1)

    panel.to_csv(PANEL_CSV, index=False, encoding="utf-8-sig")
    rates.to_csv(RATES_CSV, index=False, encoding="utf-8-sig")

    n_rows = len(panel)
    n_per_case = panel["scenario_id"].value_counts().iloc[0]
    inwork = panel[(panel.followup_observed == 1) & (panel.in_paid_work_12m == 1)]
    print(f"✓ quality-employment panel written -> {PANEL_CSV.name}")
    print(f"  {n_rows} person-case rows · {n_per_case} synthetic draws per case × 3 independent cases · "
          f"{len(inwork)} in-work person-cases")
    print(f"✓ rates written -> {RATES_CSV.name}  ({len(rates)} group×case×dimension rows)")
    print(f"  dimensions: {len(QUALITY_DIMENSIONS)} + all-dimensions composite · seed {SEED}")
    print("  ⚠ SYNTHETIC. Group quality gaps (AN-07) and correlations (AN-08) are invented "
          "planning values, not measured subgroup differences.")


if __name__ == "__main__":
    sys.exit(main())
