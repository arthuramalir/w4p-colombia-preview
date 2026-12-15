# Field measurement options + synthetic stand-ins (rehearsal)

**Purpose:** this folder rehearses possible data collection protocols using synthetic
stand-ins. Stakeholder sign-off is deferred for the current prototype. The v0 financial
layer is a cost-and-consequence comparison, not a portfolio optimizer. Possible questions:

1. **Which zone/partner to fund next?** (trust levels + participation dynamics per zone)
2. **When to scale, pivot, or stop?** (fatigue thresholds, referral capacity, gain per session)
3. **Which measurement could inform a decision, and what would it take to collect it?**
4. **Where is the concentration risk?** (learning-roster dependency on a few connectors)

**Epistemic guard:** everything in `out/` is tagged `synthetic_instrument` - it sits
**below the epistemic cut**. Synthetic tables may test instruments and pipelines. They
may **never** calibrate a real program parameter, establish a causal effect, or be cited
as field evidence.

## The admissibility rule: counterfactual collectability

A synthetic table is admissible only if a **real, named field instrument** could have
produced it - same schema, same sample logic, same biases, same error modes, at a cost
someone could actually pay. Every table below therefore ships in three forms:

| form | file | who uses it |
|---|---|---|
| instrument spec (protocol, sample plan, illustrative cost assumption) | this document | field team / partner |
| synthetic stand-in (seeded CSV) | `out/*.csv` | pipeline rehearsal, workshops |
| measurement option (question and unverified test-cost assumption) | `contracts/example_decision_output.json` -> legacy `value_of_information` field | research / program team |

The stand-ins are **generated, never hand-written** (`generate_instruments.py`, seed
20261021), so nobody mistakes them for observation. No real names, no real organization
names, no testimony text: persons carry only traits sampled from the real aggregate
distribution of the 65 ethnographic profiles (gender 80/20, age brackets, occupations).
**These CSVs are publishable in the public repo; `raw/perceptions.json` is not** (2 real
names - hence the gitignore).

## How to run

```powershell
cd windtunnel\rehearsal
python generate_instruments.py     # writes out/ + ground_truth.json + manifest.json
python test_recovery.py            # runs pipeline.py on out/, writes RECOVERY_RESULTS.md
```

`pipeline.py` contains the estimators only - it **never reads** `ground_truth.json`.
`test_recovery.py` compares estimates to truth with tolerances declared *before* each run.

## The six instruments

**Cost caveat:** amounts below are unverified illustrative COP assumptions carried over
from an earlier design exercise. They are not partner quotes, approved budgets, or
calculated EVPI/EVSI. The synthetic rehearsal does not establish test cost or value.

### 1. Session attendance register - `out/attendance_panel.csv` (1,426 rows)
- **Instrument:** add two columns to the register partners already keep:
  `first_time` (yes/no) and `invited_by` (who invited you - the referral chain).
- **Obtainability:** **free** - the M1 pilot sessions themselves; the columns are the
  whole intervention. No new fieldwork.
- **Unlocks:** referral share (organic growth capacity -> R1/L1 direction), fatigue
  threshold (attendance collapse point -> realistic session cadence), per-zone flows.
- **Fingerprint:** ~8% of first-time rows lose the inviter (people don't fill it in).
- **Illustrative cost assumption:** 0 marginal / ~1M COP for partner training; verify scope and quotes.
- **Portfolio relevance:** *when to scale* - if referral share is high, growth is
  cheap; if low, every new participant costs outreach money.

### 2. Trust battery v1 (two-wave) - `out/trust_survey.csv` (101 rows) - **REJECTED**
- **Instrument:** 5-item Likert trust battery, pre at first attendance, post after the
  program block; 30 attenders + 10 non-attenders per zone.
- **Result:** zone trust **levels** recover cleanly (all 3/3 within 0.05), but the
  **per-session gain does not**: at realistic exposure (~10.7 sessions/quarter) the
  battery is pinned at ceiling for 62/65 responses, and the naive estimator reads
  **0.05 vs a true 0.15**. Worse, the naive attendance->trust correlation flips
  **negative (-0.30)**: a funder reading this survey alone would conclude attendance
  *hurts* trust. Kept on disk as the audit trail of why v1 was rejected.
- **Illustrative cost assumption:** 9M COP; not a verified quote. The synthetic rehearsal rejects this estimator/design for gain recovery; it does not establish monetary value.

### 3. Trust battery v2 (per-session waves) - `out/trust_panel.csv` (379 rows)
- **Instrument:** same 5 items, but a wave after **each of the first 3 attendances**
  (in-field, complete) + one follow-up wave at full exposure (15% non-response).
- **Unlocks:** per-session trust gain (`gain_g1`, `trust_threshold`), zone levels,
  and - via the v3 ordinal analysis below - the social-desirability bias itself.
- **Naive result on v2: 0.085 vs true 0.15 - partial (lower bound).** Decomposition:
  ~-0.04 item-level truncation (43.6% of wave-2 items pinned at 5) + ~-0.03 noise.
- **v3 ordinal result: 0.143 vs 0.15 - RECOVERED** (tol 0.04), and the model
  separately recovers the +0.07 social-desirability bias as **0.060**. The fix is
  analysis-side, not fieldwork-side: a censored-ordinal item model (thresholds
  0.3/0.5/0.7/0.9 from the battery's declared scoring rule; per-person latent trust
  integrated on a grid; free: gain, bias, item noise, person spread, zone means).
  Saturated waves become *informative* instead of destroyed. `pipeline.py::
  recover_trust_gain_ordinal`, multistart L-BFGS-B.
- **Rehearsal result:** v2 protocol + v3 analysis recover the known synthetic gain,
  bias, and zone levels under the generated data conditions. No real-world estimate or
  monetary value is established.
- **Portfolio relevance:** *which zone to fund next* - with v3, survey-based gains
  are no longer lower bounds; the funder also learns how much of the measured
  "gain" is social desirability, which is what separates a real trust shift from a
  polite interview.

### 4. Forms time audit - `out/forms_audit.csv` (40 rows)
- **Instrument:** one week of time sheets per partner: hours on W4P forms vs hours on
  delivery, records written.
- **Obtainability:** 5 partners x 1 week; exists nowhere today - this is the only
  measurement that can close the B1/R3 hinge (does reporting crowd out delivery?).
- **Unlocks:** `crowding_out_g` (recovered -0.178 vs -0.2), hours per record
  (0.517 vs 0.5 - partial, self-report noise).
- **Illustrative cost assumption:** ~3M COP (interviewer + transcription); verify locally.
- **Portfolio relevance:** *what measurement to mandate* - if forms crowd out delivery,
  mandating MORE measurement destroys value; B1 fires.

### 5. Learning-exchange roster - `out/learning_roster.csv` (425 rows)
- **Instrument:** 15-minute roster block in the M1 workshops: "who have you exchanged
  learning with, across which projects?" (person x organization, tie typed:
  thematic / infrastructure / institutional / funding). This is Julia's interconnection
  mapping used as a data-collection instrument.
- **Unlocks:** tie densities per loop type (4/4 recovered within 0.08), funding-loop
  concentration: **0.79 of funding ties route through one hub organization** (truth
  0.70, partial - small n) -> the HHI-style single-point-of-failure metric.
- **Illustrative cost assumption:** ~6M COP (3 workshops), or potentially lower if folded
  into existing sessions; confirm feasibility and actual resource cost.
- **Portfolio relevance:** *concentration risk* - the portfolio may depend on one
  connector org; lose it and the funding loop breaks.

### 6. Institutionalization scan - `out/adoption_records.csv` (120 rows)
- **Instrument:** quarterly 2-hour document scan per partner: budget lines, job
  descriptions, policy docs mentioning the conectora figure (rate recovered 0.167 vs
  0.18).
- **Illustrative cost assumption:** ~2M COP, mostly internal staff time; verify effort and
  treatment of staff time.
- **Portfolio relevance:** *exit/sustainability path* - adoption rate is the leading
  indicator that the practice survives without grant funding.

## Recovery-test results (seed 20261021)

Full table in `RECOVERY_RESULTS.md`. Summary: **13 recovered, 4 partial, 0 core
failures**; the partials are themselves the findings:

| partial | why | resolution |
|---|---|---|
| trust gain v1 (naive) | battery saturation + fixed-bias deflation | rejected design (9M COP saved); v2+v3 replaces it |
| trust gain v2 (waves) | truncation at scale ceiling + n | **fixed by v3: 0.143 vs 0.15, recovered** |
| recording cost | self-report noise, n=40 weeks | double the audit weeks if precision matters |
| funding hub share | n funding ties ~57 | larger roster sample if the risk call matters |

**Negative control (deliberate, expected):** L1 direction (does participation build
trust, or does trust drive participation?) is **not identifiable** from two waves - both
directions associate (+0.34 pre-trust->join; naive change-correlation artifact
-0.30 that even flips sign). Resolving it needs 3+ trust waves spanning a full quarter,
or possibly randomized invitation order. This is a candidate measurement design for
structural uncertainty; its feasibility, cost, and decision value are not established.

**Field question suggested by the rehearsal:** the synthetic panel DGP offers 8
sessions/quarter while a registry assumption says fatigue may emerge at 4. Check the
actual session cadence and definitions in real records before drawing any conclusion.
The proposed register columns may improve descriptive measurement; they do not
automatically identify a fatigue threshold or causal effect.

## Iteration history (audit trail)

1. v1 tables generated (seed 20261021), v1 tolerances declared, v1 verdicts recorded.
2. v1 could not recover the gain - diagnosis: saturation at realistic exposure.
3. Instrument v2 (`trust_panel`) designed; its estimator rule ("earliest adjacent wave
   pair with headroom in every zone") and tolerance (0.05) were declared **before** its
   first run. v2 uses a **separate RNG stream (seed+1)**; the five v1 CSVs were
   regenerated byte-identical (MD5 verified) so no v1 verdict changed.
4. v2 recovered direction but read low (0.085). v3 was then specified as a
   censored-ordinal item model (thresholds from the battery's declared scoring rule,
   nothing from ground truth); its tolerance (0.04) and estimator spec were declared
   **before** its first run. Result: **gain 0.143 vs 0.15 recovered, bias 0.060 vs
   0.07 recovered** (multistart L-BFGS-B; two numerical bugs in the first attempt -
   an index-gather shape and a `log1p(-1)` saturation - were fixed before any result
   was accepted).

## Guards

- `synthetic_instrument` tag on `ground_truth.json` and `manifest.json`.
- No real PII, no real organization names, no testimony text in any output.
- Estimators (`pipeline.py`) are importable for the real tables later - the same code
  path will run on field data; only the CSVs change.
- What the rehearsal does NOT model: invitation's causal effect on attendance beyond
  the recorded column, attrition of persons out of the zone, interviewer effects.
