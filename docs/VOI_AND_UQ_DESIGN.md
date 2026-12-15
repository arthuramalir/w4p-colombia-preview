# Value of information & uncertainty quantification — design

**Status reviewed:** 9 November 2026. Proposed design, originally drafted
28 October; companion to [`BIAS_AUDIT_DESIGN.md`](BIAS_AUDIT_DESIGN.md).

> **In brief:** VOI answers one question for this project — *which measurement,
> collected how, would most change an allocation decision?* The project computes
> uncertainty bounds and deterministic scenario comparisons, and records learning
> questions. It does **not** yet compute a measurement-value ranking or EVSI.
> The bounds-based expression below is a proposed prioritisation heuristic, not
> expected information value. A simulation engine alone would not establish the
> distributions, observation model, consequences and costs needed for EVSI.
> The proposed register includes *who bears the measurement cost*.

For current priorities see [the work plan](PROJECT_STATUS_AND_NEXT_STEPS.md).
Maximin and minimax-regret portfolio comparison are implemented separately;
they do not value learning. Graph-aware portfolio interactions, Black–Litterman
adaptation and the broader world engine remain research directions.

---

## 1 · Proposed four-layer architecture

The diagram is a design reference, not an implemented end-to-end pipeline.
The existing custom participation/fairness experiment is separate from L1.

```
L0  semantic / evidence      claims, coupling matrix K, perceptions,
                             skeleton + warrants (skeleton_warrant.csv)
       │                     ▼
L1  world engine (M2)        C(α)=(1−α)I+αK opinion dynamics, mechanisms,
       │                     observation process, quality-employment module
       │                     (job_quality_synthetic panel = its test input)
       ▼
L2  portfolio layer          packages = bundles of views over envelopes;
                             multi-objective robust optimization; Pareto set
       │                     (existing pareto_package_ids in model.py)
       ▼
L3  decision layer           objectives → envelopes → decision hinges;
                             THIS DOCUMENT: bounds-based VOI, later EVSI;
                             bias-audit gates as feasibility checks;
                             humans commit (Screen 6)
```

**Research connection to investigate.** A future design could connect explicit
intervention hypotheses to outcome scenarios and ask whether additional evidence
would change the preferred option. Black–Litterman provides an inspiration for
combining a baseline with uncertain views; no such adaptation is implemented.
Documentary warrant labels do not supply calibrated view variances, employment
effects or an observed link between participation and job quality.

**Current boundary.** Synthetic package enumeration, maximin and minimax regret
are already implemented in the financial layer. They compare assumed outcomes;
they neither validate source KPIs nor calculate a measurement-value ranking.

---

## 2 · Decision hinges — where VOI comes from

An **objective** (L1 contract row) becomes an **envelope** (L3) by replacing
its point target with a range the evidence supports; a **decision hinge** is
where a choice is *indifferent at the envelope's edge*:

```
objective o, envelope [lo, hi]
package A beats package B on o  ⟺  Δ(A,B) > 0 for all θ ∈ envelope
hinge ⟺  the sign of Δ(A,B) flips somewhere inside the envelope
```

Formally the hinge set is where `inf_{θ∈E} Δ(A,B) ≤ 0 ≤ sup_{θ∈E} Δ(A,B)`.
Schema fields already reserved for this in
`windtunnel/contracts/decision_output.schema.json`: `decision_hinges`,
`envelopes`, `value_of_information` — currently scaffolding; this document
defines their computation.

Within this proposed ranking heuristic, a range crossing no hinge has no
identified leverage on the modeled choice. That is not a general statement of
zero information value: other decisions, outcomes or model structures could
matter. Hinge crossing is a screening idea, not a formal VOI calculation.

---

## 3 · Proposed bounds-based prioritisation heuristic

**Proposed definition (Stage 1, not implemented).** For information candidate *c*
affecting parameter *p*:

```
VOI_bounds(c) = W(p) × L(p → hinges) ÷ C(c)
```

| Term | Meaning | Source |
|---|---|---|
| `W(p)` | current decision-relevant width of *p*'s uncertainty — not its raw variance, but the slice of its range that lies inside envelopes crossing a hinge | registry `sweep` ranges × envelope edges; for outcome rates the **Manski bound widths** from audit M4.1; for group gaps the **Wilson gap widths** from M5 |
| `L(p → hinges)` | fraction of *p*'s swept range where the preferred package flips (0 or 1 per hinge; summed over hinges) | envelope arithmetic over `pareto_package_ids` |
| `C(c)` | measurement cost of candidate *c* — money, time, **and burden** | the register (§4), required field |

Computing expected information value requires justified distributions over
uncertain quantities and future observations, together with a decision-value
function and information costs. These are not established here. Bound widths
can inform a learning discussion, but widths or simulated trajectories alone
do not value information. The proposed heuristic and later EVSI need separate
specification and validation.

**Historical audit motivations (October snapshot; not a computed VOI ranking):**

1. **In-work sample size** dominates: M5 shows every quality gap unresolvable
   at planning-cohort n (bound widths ±0.3–0.5). Widening follow-up or
   enrolling more in-work people is a candidate measurement improvement; its
   effect on a decision has not been valued.
2. **Follow-up rate** (M4.1: 18pp width) — improving retention from 82% to
   95% shrinks every outcome envelope proportionally.
3. **Intersectional cell measurement** (M6.1: Fréchet width) — a instrument
   that records women-youth jointly converts a bound into a number; nothing
   else in the current data can.
4. **Validation of KPI rows** (M3.2: hard FAIL) — cheap, and until it clears,
   the hard gate blocks the table from anchoring figures at all: validation
   is not merely *a* candidate, it is the gate everything else waits on.

---

## 4 · The information-candidate register

The VOI candidate pipeline already exists in prototype form: Screen 5's
measurement register in `app_pages/allocation_flow.py` (rows: measurement
name, cost, who bears it, feasibility). The design promotes it from UI state
to a versioned contract:

```jsonc
{
  "candidate_id": "string",
  "uncertain_parameter": "registry parameter_id or outcome dimension",
  "affected_objectives": ["objective_id", ...],
  "affected_hinges": ["hinge_id", ...],          // filled by L3
  "current_bounds": {"kind": "wilson|manski|frechet|sweep", "lower": 0, "upper": 0},
  "stage": 1,                                     // 1 = bounds, 2 = EVSI
  "measurement_cost": {
    "cop": 0,                                     // direct cost
    "weeks": 0,                                   // time to result
    "respondent_burden_hours": 0,                 // borne by participants
    "who_bears": "participant|implementer|funder|researcher"  // REQUIRED
  },
  "equity_relevance": "string",                   // which audit metric it moves
  "ethical_constraints": "string",                // guardrail-6 screening note
  "evidence_status": "candidate|scheduled|collected|rejected"
}
```

**Required fields that are ethical, not administrative:**

- `who_bears` — every measurement shifts cost onto someone. A measurement
  whose VOI is high because it externalizes burden onto participants with the
  least power (the very groups M1 shows under-represented) must be *visible as
  such* in the ranking. The register ranks by VOI ÷ cost **and** shows who
  absorbs the denominator.
- `equity_relevance` — links each candidate to the audit metric it moves
  (e.g. follow-up instrumentation → M4.1; joint women-youth instrument →
  M6.1). A candidate that moves no audit metric and crosses no hinge does not
  belong in the register.
- `ethical_constraints` — screen-6 human commit: some measurements are ruled
  out regardless of VOI (consent, burden, dignity). The constraint is recorded
  before ranking, not after.

---

## 5 · Uncertainty quantification — the standing rule set

1. **Envelopes, not point forecasts.** Every quantity crosses the decision
   layer as `[lo, hi]` with a declared kind (`ci_95`, `sweep`, `worst_case`,
   `weighting_sensitivity`). The kind is part of the number; mixing kinds in
   one arithmetic (e.g. averaging a Wilson interval with a sweep range) is a
   contract violation.
2. **No composite scores.** Multi-objective means the frontier stays a
   vector: existing `pareto_package_ids` (financial_layer/model.py) is the
   L2 entry point. Covariances between objectives are **owner-set and swept**,
   flagged `ASSUMPTION`, never estimated from a corpus that cannot support
   them.
3. **Risk measures are per-objective and envelope-native.** Tail risk for
   objective *o* = width of *o*'s worst-case envelope across the scenario
   set (low/base/high), not a variance of a fitted distribution. Existing
   precedent: missing-outcome bounds in `model.py` `synthetic_employment_summary`.
4. **Records-are-not-agents (A-10) holds in UQ.** Bounds over records are
   bounds over *documents*; bounds over agents exist only inside L1
   simulations, clearly labelled synthetic. The job-quality panel is an L1
   input precisely for this reason.
5. **Differential uncertainty stays differential.** Envelopes are per-group.
   Pooling women_young's 18pp attrition width into a global figure would
   erase the group the programme targets (audit M4.1 computes per-group for
   exactly this reason).

---

## 6 · Possible later EVSI extension

A later EVSI implementation would require a justified observation model,
distributions, decision consequences and measurement costs. Engine trajectories
and sensitivity indices alone are insufficient. The following table records
the earlier design proposal; schema compatibility remains to be tested:

| | Proposed Stage 1 | Possible Stage 2 |
|---|---|---|
| `current_bounds` | evidence-derived (Wilson/Manski/Fréchet/sweep) | simulated envelopes over engine trajectories |
| VOI formula | `W(p) × L(p→hinges) ÷ C(c)` | `E[max utility after measurement] − max utility now` (EVSI), integrated over the engine's ensemble |
| Ranking input | bound width | Sobol total-order indices (M3) identify which uncertain inputs drive output variance; PRIM maps the regimes where hinges flip |
| Probabilities | None used by the heuristic | Need an explicitly justified model; synthetic probabilities remain assumptions |

**Design requirements for a later implementation (not external preregistration):**

- The EVSI computation must consume the *same* register — no parallel
  candidate list appears at Stage 2.
- Sobol indices describe *sensitivity*, not information value. EVSI must be
  defined through the expected improvement in the best decision after a
  measurement, using the observation model; multiplying sensitivity or a
  hinge-crossing score by a cost ratio does not establish EVSI.
- Every Stage-2 number inherits the synthetic-ensemble label until measured
  outcomes exist to validate the engine against (the engine's calibration
  target is the M5/M4 bound structure, not point values).

---

## 7 · Relationship to the other three components

- **Trust core** → a future estimator should retain registry and audit input
  versions. Existing hash checks support traceability, not correctness of a
  valuation or completeness of an observation model.
- **Quality dataset** → `job_quality_synthetic_panel.csv` is L1's
  quality-employment test input and the *template* for what a measured version
  would contain — the register's candidates are literally "which of these
  columns do we measure for real, first?"
- **Bias audit** → supplies `current_bounds` (M4.1, M5, M6.1), the gate that
  blocks premature optimization (M3.2), and `equity_relevance` targets.

---

## 8 · Research work if this method is pursued

1. Specify one decision and a measurement that could change it; identify the
   information cost and who bears it. Use the current learning register as input.
2. Test whether the proposed bounds/hinge heuristic is well defined and useful.
   Bounds alone do not supply validated hinges, compatible cost units or views.
3. If implementing a heuristic, label and compare it against a simple baseline;
   do not call its output expected information value.
4. For EVSI, separately specify distributions, an observation process and
   decision consequences. Test against a small problem with a known solution
   before any larger engine integration.

**Do-not-say guardrails for this layer** (from windtunnel/README.md, restated
because they apply here): no unsupported outcome forecasts or probabilities,
no composite information-value score hiding its inputs. The current register
records learning candidates; a computed ranking remains proposed. Humans decide
which measurements and interventions to fund.
