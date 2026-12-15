# Financial decision layer — employment first

**Status reviewed:** 5 November 2026

> **In brief:** the financial layer now follows the decision object's primary
> outcome — paid work 12 months after support entry. The cohort, cost ledger and
> effect table are synthetic, replaceable stand-ins. The figures are not measured
> programme costs, treatment effects, causal cost-effectiveness, ROI, or a real
> funding recommendation. Current priorities are in
> [`../docs/PROJECT_STATUS_AND_NEXT_STEPS.md`](../docs/PROJECT_STATUS_AND_NEXT_STEPS.md).

The combined app presents this module as **Decisions → 3 · Costs & packages**,
the outcome view as **Decisions → 2 · Outcome: paid work at 12 months**, and the
committee flow as **Decisions → Quarterly allocation**. The legacy preference
index over operational proxies is retained only in a collapsed expander and is
not used for ranking or selection.

## Current scope

- One primary outcome: `paid_work_transition_12m`, with a person-level synthetic
  baseline/endline cohort.
- A project-linked synthetic cost ledger whose grant lines reconcile exactly to
  `packages.cost_base_cop`.
- Synthetic low/base/high employment effects by package; the base case is
  computed from the cohort, and low/high are stress cases, not confidence
  intervals.
- Package-level transition rates with Wilson intervals, and supported-minus-
  comparison contrasts with Newcombe intervals.
- Cost per modeled transition, separating grant cash, unrecovered investment
  principal, in-kind value, and participant time.
- Exhaustive enumeration of all 256 package subsets under a synthetic grant
  budget and optional zone-coverage constraint, shown under three transparent
  orderings: base transitions, worst case, and cost per modeled transition.
- A mandatory BAU / no-new-package alternative. Existing BAU activity and
  outcomes are not measured or treated as zero.

## Employment-spine files

| File | Contents |
|---|---|
| `data/employment_cohort_synthetic.csv` | 480 people (360 supported / 120 comparison), all out of paid work at baseline; 81.5% follow-up. Blank 12-month outcomes for missing follow-up. |
| `data/employment_cost_ledger_synthetic.csv` | 59 project-linked lines: grant, investment, in-kind, and participant time. Grant COP 147.0M, investment principal COP 20.0M, unrecovered COP 12.0M. |
| `data/package_employment_effects.csv` | Package × low/base/high effect rows. Base is computed from the synthetic cohort; low/high are base ∓ 8 pp; M1 has zero assumed effect. |
| `data/outcome_definitions.csv` | `paid_work_transition_12m` and `quality_employment_12m` definitions, including the missing-outcome rule. |

The generator is
[`build_employment_spine_synthetic.py`](build_employment_spine_synthetic.py)
(seed-fixed, deterministic). The loader validates unique person IDs, baseline
eligibility, blank outcomes for missing follow-up, allowed arm values, and exact
grant reconciliation. Re-running the generator is only for regenerating the
demonstration, never for overwriting real data.

## Other data files

| File | Contents |
|---|---|
| `data/packages.csv` | Eight illustrative activity/measurement packages with synthetic COP cost ranges and delivery zones. |
| `data/cost_lines.csv` | Base cash line items, synthetic in-kind values, unpriced participant hours, recurrence and payment-profile labels. |
| `data/consequences.csv` | Low/base/high operational scenario quantities and their provenance/causal labels. |
| `data/cash_flow_profiles.csv` | Assumed quarterly payment shares for delivery and follow-up measurement. |
| `data/scenarios.csv` | Named structural and implementation stress scenarios; no probabilities. |
| `data/scenario_multipliers.csv` | Synthetic owner-set multipliers for specified package/indicator combinations. |
| `data/preference_scenarios.csv` | Synthetic owner preference presets for the legacy index. |
| `data/employment_synthetic_scenarios.csv` | Fixed low/base/high scenario rates for one hypothetical baseline-eligible cohort, split into four non-overlapping demographic cells. |
| `data/employment_synthetic_financing.csv` | Fixed grant and investment flows by scenario, with recycled capital identified as a repayment subset. |
| `data/job_quality_dimensions.csv` | Seven job-quality dimensions plus the all-dimensions composite: definitions, thresholds, instrument proposals, data availability. |
| `data/job_quality_anchors.csv` | Anchor table: every real reference vs. every invented planning value, each with verification status. |
| `data/job_quality_rates.csv` | Quality-dimension achieved rates by scenario × demographic cell. Regenerate: `python financial_layer/build_job_quality_synthetic.py`. |
| `data/job_quality_synthetic_panel.csv` | Person-level synthetic quality panel (seed-fixed), provenance-stamped. |

All package costs, in-kind values, participant hours, consequence ranges, payment
timing, scenario multipliers, and preference weights are tagged `synthetic_demo`.
The legal monthly minimum wage used as a 2026 public scale anchor is COP
1,750,905; the 1.5 multiplier in some illustrative staff lines is a synthetic
planning assumption, not a loaded payroll cost or contractor quote. For the
current legal instrument, see [Decree 0159 of
2026](https://dapre.presidencia.gov.co/normativa/normativa/DECRETO%20No.%200159%20DEL%2019%20DE%20FEBRERO%20DE%202026.pdf),
which maintains that amount. No current local package budget was found to ground
these estimates.

Package low/high cost ranges are proportionally distributed across their base
cash lines so the ledger reconciles to the package range. This allocation is a
convenience for the demonstration and is not a line-level quote. Priced in-kind
resources are not included in the funder cash budget; participant hours remain
unpriced. A combined economic-resource total is therefore not presented.

The outcome ranges are scenario inputs, not observed values or treatment-effect
estimates. Scenario multipliers stress possible model structures; they are not
probabilities. The demonstration assumes package quantities do not duplicate
participants, teams, or cohorts. Real use would need privacy-safe IDs and
de-duplication rules.

## Calculation rules

- **Transition rate:** paid-work transitions divided by completed follow-ups.
  Missing follow-up is reported separately and never coded as unemployed.
- **Wilson interval:** sampling-style interval for one arm's proportion. It is
  not a causal interval.
- **Effect:** supported rate minus comparison rate, in percentage points. The
  displayed interval is a Newcombe hybrid-score interval for the difference.
  The comparison group is not randomised, so this is a scenario contrast.
- **Incremental modeled transitions:** `n_supported × effect_pp / 100`, summed
  over selected packages. This applies the follow-up contrast to all assigned
  supported people, assuming the missing-follow-up contrast is the same. That is
  a stated modeling assumption, not an observed count.
- **Grant cash:** selected package cost under the chosen package cost case. The
  base case equals the ledger's grant lines exactly. Low/high are package-range
  sensitivity cases, not alternate line-item ledgers.
- **Net resource cost:** grant cash plus unrecovered repayable investment
  principal. In-kind value and participant time are not added.
- **Cost per modeled transition:** net resource cost divided by modeled
  incremental transitions. Undefined when the effect is zero. It is not
  cost-effectiveness, ROI, or value for money.
- **Portfolio feasibility:** grant cash ≤ the selected synthetic budget and the
  package set covers at least the selected number of delivery zones. The
  contract's concentration-HHI cap and risk posture are declared guardrails, not
  computed filters in this enumeration.
- **Portfolio ranking:** exhaustive enumeration of all 256 package subsets under
  three transparent orderings: highest base transitions, highest worst case
  (minimum across low/base/high), and lowest cost per modeled transition for sets
  with at least five modeled transitions. No probabilities or real-world optimal
  allocation is claimed. A separate minimax-regret comparison is described below.
- **Legacy preference index:** normalized weighted sum over three operational
  proxies. It is collapsed and labelled, and is not used for ranking.

The pasted research example's equity-preference arithmetic is not copied
blindly: for A1+A2+A7, 74 women completers, 0 milestone teams, and 3 follow-up
records with weights 0.75/0.15/0.10 gives **0.605**, not 0.620, under its stated
normalizers (100/10/6). The interface recalculates outputs from the underlying
records.


## Robust decision-making and minimax regret (5 November 2026)

Implemented in `robust.py`, with editable, explicit package-by-scenario inputs
in `data/robust_scenarios.csv`. Open the financial page's portfolio-comparison
tab and use **Robust decisions under competing assumptions**. This augments the
existing low/base/high tables; it does not replace them.

The question is: which affordable package set has the smallest worst shortfall
against what we would choose if the scenario were known? The objective is
**modeled additional paid-work transitions at 12 months**, not financial return,
job quality, a combined preference score, or measured causal impact.

For portfolio P and scenario s:

- `Y(P,s) = sum(n_supported_i * effect_pp_i(case_s) / 100 * multiplier_i,s)`.
- `C(P,s) = sum(package_cost_i(cost_case_i,s))` (grant cash only).
- `F_s` contains every subset within the grant budget and minimum delivery-zone
  constraint in scenario s. BAU is always included as an explicit comparator,
  exempt from the new-delivery coverage requirement.
- Candidates must be feasible in **every selected scenario**: intersection of F_s.
- `B_s = max(Y(Q,s) for Q in F_s)` is the scenario-specific feasible benchmark.
  It can include a portfolio that would be unaffordable in another scenario.
- `regret(P,s) = B_s - Y(P,s)` for feasible portfolios; infeasible rows have
  undefined regret and are excluded from candidate ranking.
- Minimax regret minimizes `max_s regret(P,s)` over robust-feasible candidates.
- Maximin instead maximizes `min_s Y(P,s)` over those same candidates.

There is no averaging across scenarios and no probability distribution. The
ranking displays all tied minimax portfolios (absolute tolerance 1e-9 transitions).
Within ties, lower maximum scenario grant cash, then portfolio name determine
display order; they do not imply stronger employment evidence. Monetary columns
are COP. Negative modeled gains are retained, so BAU can be preferred.

### Default scenario assumptions

| Scenario | Assumptions | Evidence status |
|---|---|---|
| Reference | Base effect contrasts and base grant costs | Synthetic assumption |
| Weak local demand | Low contrasts; A4 multiplier 0, A5/A6 multipliers 0.25 | Synthetic assumption |
| Access delivery failure | Base contrasts; A2 multiplier 0, A1/A7 multipliers 0.4 | Synthetic assumption |
| Cost pressure | Base contrasts and high grant costs | Synthetic assumption |
| No additional gain | All effect multipliers 0; base costs still occur | Synthetic assumption |

All other multipliers are 1. These values are invented stress assumptions, not
estimates extracted from PDFs or calibrated probabilities. Multipliers operate
on signed contrasts, not employment probabilities. Every scenario explicitly
covers every package, including M1. Unknown cases, missing/duplicate package
rows, and nonfinite or negative multipliers are rejected.

The scenario selector changes the uncertainty set and therefore may change the
ranking. It is independent of the page's headline cost/effect selectors. The
page shows the full robust-feasible ranking, an inspectable scenario table, and
scenario-specific leaders. Leaders use lower grant cash then name to break
outcome ties. Input and full-audit CSV downloads support review.

### Interpretation and next evidence

BAU's zero is **zero additional modeled outcomes** from new packages; existing
BAU activity, outcomes and costs remain unknown. The no-additional-gain scenario
may make all worst-case outcomes zero, leaving maximin tied. Regret can still
differ in other scenarios. Adding or removing scenarios is a substantive decision
assumption, not a way to tune a preferred answer.

Package gains are still additive and assume no participant overlap. The access
scenario is a stress test, not an estimated interaction. Repayments, liquidity,
quality/equity constraints, capacity, and information value are not modeled in
this objective. M1 has costs but no direct employment gains, so the model cannot
value its learning benefit. Budget feasibility concerns grants, not total capital.

Replace assumptions only with traceable, definition-compatible evidence: verified
package budgets, cohort and comparison outcomes, implementation records, and
partner-validated mechanisms. Historical or external data can inform scenarios
but do not automatically identify programme effects. Retain adverse scenarios
when evidence does not exclude them.

Validation: `python financial_layer/test_robust.py` includes a hand-calculated
example where maximin and minimax choose different portfolios, scenario-dependent
budget feasibility, BAU, negative gains, ties, scenario selection and bad inputs.

## Quality-employment layer (added 28 October 2026)

`paid_work_transition_12m` counts people in work; it says nothing about whether
that work is decent. The quality layer adds seven dimensions — formal contract,
social-protection enrolment, earnings at/above minimum wage, adequate hours,
six-month retention, no safety incident, voice at work — as a strict extension
of the existing outcome: same synthetic cohort, same low/base/high cases, rates
conditional on being in paid work at 12 months.

- **Definition:** `outcome_definitions.csv` row `quality_employment_12m` — a
  strict all-dimensions headcount, not a weighted index; every component stays
  visible (repo rule: no composite scores).
- **Generator:** `build_job_quality_synthetic.py` (seed-fixed, deterministic).
  Dimensions share one latent quality propensity (Gaussian-threshold copula),
  so formality/protection/earnings move together as they do in reality — the
  joint distribution future portfolio methods need. Validation runs on every
  build: rate bounds, composite ≤ marginals, reference rates vs targets, group
  ordering, no encoding for out-of-work people.
- **Anchors:** real references (COP 1,750,905 minimum wage — Decree 0159 of
  2026; corpus informality claims) are separated from invented planning values
  (group gaps, cross-dimension correlation) in `job_quality_anchors.csv`, each
  row tagged with verification status. The group gaps and correlations are
  **invented**, not measured — anchor AN-07/AN-08 say so in the data itself.
- **Known limits, computed:** the bias audit (M5) reports that at planning-
  cohort scale (~35 and ~24 in-work people), no group gap in any dimension is
  statistically resolvable — bounds are ±0.3–0.5 wide. That bound width is a
  value-of-information input, not a defect to hide.
- **Loader:** `model.load_job_quality_data()` and
  `model.synthetic_quality_summary(rates, scenario, group)`; all returned
  values carry `evidence_status = synthetic_assumption`.

## Causal and reporting guardrails

- The underlying neural model's AUC, link scores, SHAP values, claim
  co-occurrence and causal skeleton do not supply intervention effects or
  financial returns.
- `not_a_causal_effect` / `scenario_contrast_not_causal_effect` is retained
  beside each synthetic consequence. A scenario difference means only that the
  displayed inputs changed under a named assumption.
- Do not call the outputs expected impact, cost-effectiveness, ROI, impact per
  peso, an optimal portfolio, or VOI.
- The 25M COP sum of illustrative measurement costs in the older decision
  example is not an intervention budget or a VOI result.
- No probabilities are assigned to structural scenarios, and no Monte Carlo
  draws are made from arbitrary low/base/high values.
- The app is read-only and never writes a user selection or run to disk.

## Replacing synthetic records

Before loading actual financial information, retain source ID, source/date,
currency and price year, actual/committed/forecast status, cash versus in-kind
treatment, owner, validation status, and the measurement definition for each
consequence. Reconcile package costs to partner budgets/agreements/actuals.
Keep external causal studies separate and document population, intervention,
design, and transportability limits. Do not replace synthetic numbers with a
single point estimate when only a range is supportable.

The full employment-spine contract, schema and replacement path is in
[`../docs/EMPLOYMENT_SPINE_DECISION_OBJECT.md`](../docs/EMPLOYMENT_SPINE_DECISION_OBJECT.md).
The real-data collection playbook is
[`../docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md`](../docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md).

## Commands

```powershell
python financial_layer/build_employment_spine_synthetic.py
python financial_layer/test_employment_spine.py
python tools/app_smoke_test.py
```
