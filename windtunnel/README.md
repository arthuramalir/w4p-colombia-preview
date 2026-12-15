# windtunnel — schema-led synthetic database (M0 implemented)

**Status reviewed:** 26 October 2026

Implements **M0** of `../SYNTHETIC_DB_THEORY_AND_DESIGN.md`: parameters as
first-class versioned objects, run registry, L1/L3 contracts, visualization.

**Plain-language status:** this is the decision model's registry and contract
scaffolding. It does not yet simulate employment or run an agent-based model.
For current project issues and sequencing, see
[`../docs/PROJECT_STATUS_AND_NEXT_STEPS.md`](../docs/PROJECT_STATUS_AND_NEXT_STEPS.md).

## Quick start

```powershell
cd windtunnel
python seed_registry.py          # seed registry from MODEL_ASSUMPTIONS §3 + design doc §4
python registry.py               # validate + guard check
python run_registry.py create --purpose "..." --n-sims 512
streamlit run app.py             # the single app: overview, decision, skeleton, registry, runs
```

`run_registry.py create` creates a frozen run record; it does **not** execute
512 simulations. The world engine is not implemented, and the current
registered run has zero simulations.

## Files

| File | Role |
|---|---|
| `app.py` | **The single Streamlit app** — multipage via `st.navigation` (Overview / Decision / Causal skeleton / Parameter registry / Runs). Read-only; dark theme in `.streamlit/config.toml` |
| `app_pages/` | One file per page; shared cached loaders in `wt_loaders.py` |
| `registry.py` | `Parameter` / `ParameterRegistry` — schema, validation, content hash, `bump()` versioning, `assert_guards()` |
| `seed_registry.py` | Seeds 27 rows: migrates MODEL_ASSUMPTIONS A-01…A-10, skeleton free params (design doc §4), **computes** calibrated values from real files (zone_activity_summary, perceptions.json, synthetic_kpis, coupling_meta). Also seeds skeleton tables + computes loop polarity from link signs. |
| `run_registry.py` | Run lifecycle: `create` (freezes registry hash) → `attach` design/results (hash-verified) → `seal` (requires verdict counts — pre-registered verdict discipline) |
| `contracts/decision_input.schema.json` | L1 JSON Schema — budget, SDG objectives, scope, typed+costed interventions, constraints |
| `contracts/decision_output.schema.json` | L3 JSON Schema — illustrative envelopes, hinges, measurement options (legacy VOI field), storylines, early warning, warnings |
| `contracts/example_*.json` | Working examples (both validate against their schemas); output example is Appendix A of the design doc |

## Data produced

- `data/parameter_registry.csv` (+ `_meta.json` with version + hash) — the registry
- `data/parameter_history.csv` — append-only audit trail of `bump()` changes
- `data/skeleton_{variables,links,loops,mechanisms}.csv` — causal skeleton v0
- `data/run_registry.csv` + `runs/<run_id>/` — frozen `parameters_used.csv`, `meta.json`, later `design.csv` + `results.csv`

## The rules this code enforces (fail loudly)

1. **Calibrated without a `calibration_source` → validation error.** Point at a measured fact or it didn't happen.
2. **Free without sweep ranges → validation error.** Free parameters exist to be swept.
3. **Guards flipped → `GuardViolation`.** K directionality as discovery (A-05), negative C entries (A-06), estimating K (A-04), records-as-agents (A-10) — any of these flipped makes results misleading by construction.
4. **Results attach only to a run whose frozen parameters still hash-match.** No silent parameter drift between run creation and result attachment.
5. **Sealing requires verdict counts** (`robust=N,contingent=N,artifact=N`) — verdicts are declared per-run, not discovered after seeing the output.

## Not yet implemented (next milestones)

- **M1 (adapted for the current prototype)**: keep an owner-led desk evidence review and explicit assumption logging. Stakeholder sign-off is deferred by project-owner choice; the tables remain an unvalidated v0 hypothesis. Compare structural alternatives as scenarios; do not describe them as validated mechanisms.
- **M2**: the world engine (agents, mechanisms, observation process) — `runs/<id>/results.csv` is its output contract
- **M3**: ensemble protocol (Morris → Sobol → PRIM) over the 13 free swept params
- **M4**: real decision objects replacing the example (validator + envelope computation)

Bumping a parameter after retuning:

```python
from registry import ParameterRegistry
reg = ParameterRegistry.load()
reg2 = reg.bump("crowding_out_g", value=0.35, reason="owner-set alternative after desk review; unvalidated hypothesis")
reg2.save()   # old row lands in parameter_history.csv; version 1 -> 2
```
