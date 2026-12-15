#!/usr/bin/env python
"""
Seed the parameter registry.

Migrates MODEL_ASSUMPTIONS.md §3 (A-01..A-10) into registry rows, adds the
causal-skeleton free parameters (SYNTHETIC_DB_THEORY_AND_DESIGN.md §4.5), and
calibrates what can be calibrated from measured facts already on disk.

Calibrated values are COMPUTED from the real files (zone_activity_summary.csv,
synthetic_kpis.csv, perceptions.json, coupling_meta.json) — not hardcoded —
so re-running after a data refresh re-pins them. Missing files fail loudly.

Run:  python seed_registry.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from registry import Parameter, ParameterRegistry, REGISTRY_VERSION, _utcnow

HERE = Path(__file__).resolve().parent
W4P = HERE.parent                      # work4progress_colombia/
ANALYSIS = W4P / "analysis"
RAW = W4P / "raw"
SNAPSHOT = "2026-10-08T00:00:00Z"


# ─── Calibration loaders (computed, never hardcoded) ─────────────────────────

def calibrate_doc_propensity() -> list[Parameter]:
    """Zone record shares → documentation propensity of the observation process."""
    path = ANALYSIS / "zone_activity_summary.csv"
    if not path.exists():
        raise FileNotFoundError(f"missing calibration source: {path}")
    df = pd.read_csv(path)
    total = int(df["source_records"].sum())
    rows = []
    for _, r in df.iterrows():
        zone_slug = str(r["zone"]).lower().replace("ó", "o").replace("á", "a").replace("é", "e")
        count = int(r["source_records"])
        rows.append(Parameter(
            parameter_id=f"doc_propensity_{zone_slug}",
            group="observation_process",
            description=f"P(API record written | activity in {r['zone']})",
            value=round(count / total, 4),
            unit="share of all source records",
            status="calibrated",
            calibration_source=f"analysis/zone_activity_summary.csv:{r['zone']} ({count}/{total} records, snapshot {SNAPSHOT})",
            assumption_ref="design_doc §4.4 (R3 documentation loop)",
            rationale="The observation process must reproduce the measured documentation asymmetry; "
                      "without it the simulated camera takes uniformly-biased photos.",
        ))
    return rows


def calibrate_perception_composition() -> Parameter:
    path = RAW / "perceptions.json"
    if not path.exists():
        raise FileNotFoundError(f"missing calibration source: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    women = sum(1 for r in data if r["attributes"].get("gender") == "woman")
    n = len(data)
    return Parameter(
        parameter_id="perceptions_women_share",
        group="observation_process",
        description="Share of women among perception records (agent-population anchor)",
        value=round(women / n, 4),
        unit="share",
        status="calibrated",
        calibration_source=f"raw/perceptions.json ({women}/{n}, snapshot {SNAPSHOT})",
        assumption_ref="A-07 (known bias: all Necoclí, all 2026 — mitigation partial)",
        rationale="Sole person-level evidence available; pins participation composition. "
                  "Bias is declared, not corrected.",
    )


def calibrate_listen_to_cocreate() -> Parameter:
    path = ANALYSIS / "synthetic_kpis.csv"
    if not path.exists():
        raise FileNotFoundError(f"missing calibration source: {path}")
    df = pd.read_csv(path)
    s = df["listen_to_cocreate_entity_rate"].dropna()
    if len(s) == 0:
        raise ValueError("no non-null listen_to_cocreate_entity_rate — cannot calibrate")
    return Parameter(
        parameter_id="listen_to_cocreate_rate",
        group="world_process",
        description="Entities that progress listening → cocreation per quarter",
        value=round(float(s.mean()), 4),
        unit="rate",
        status="calibrated",
        calibration_source=f"analysis/synthetic_kpis.csv (n={len(s)} non-null quarters, snapshot {SNAPSHOT})",
        assumption_ref="design_doc §4.5",
        rationale="WEAK calibration point: only 1 non-null quarter exists. Sweep around it; "
                  "do not treat as a firm anchor.",
    )


def calibrate_k_smoothing() -> Parameter:
    path = ANALYSIS / "embeddings" / "coupling" / "coupling_meta.json"
    if not path.exists():
        raise FileNotFoundError(f"missing calibration source: {path}")
    meta = json.loads(path.read_text(encoding="utf-8"))
    eps = meta.get("smoothing_epsilon", 0.5)
    return Parameter(
        parameter_id="k_smoothing_epsilon",
        group="opinion_model",
        description="Additive smoothing used when building the K co-occurrence matrix",
        value=float(eps),
        unit="count",
        status="calibrated",
        calibration_source="analysis/embeddings/coupling/coupling_meta.json "
                           "(0.5 vs 0.0 agreement Pearson 0.9996 — insensitive)",
        assumption_ref="A-05 (K is a document property; smoothing does not change conclusions)",
        rationale="Pinned to the value used for every measured K fact in MODEL_ASSUMPTIONS §4.",
    )


# ─── Static rows: MODEL_ASSUMPTIONS §3 migration + skeleton (design doc §4) ───

def static_rows() -> list[Parameter]:
    P = Parameter
    return [
        # — opinion model (A-01..A-10) —
        P("opinion_dimensions", "opinion_model", "Opinion-space dimensionality", 14, "count",
          status="assumed", assumption_ref="A-01",
          rationale="unmapped (160/2004) is a coding residual; agents hold no stance toward it."),
        P("coupling_alpha", "opinion_model", "Cognitive coupling strength in C(α)=(1−α)I+αK",
          0.5, "dimensionless", status="free", range_low=0.0, range_high=1.0,
          distribution="uniform(sweep)", sweep=True, assumption_ref="A-02",
          rationale="The corpus cannot identify cognitive coupling (A-04). K is fixed; α is the "
                    "only coupling knob and is swept, never estimated."),
        P("coupling_form", "opinion_model", "Functional form of the MiDS matrix C",
          "C(alpha)=(1-alpha)*I+alpha*K", "formula", status="assumed", assumption_ref="A-02",
          rationale="Free row-stochastic C needs 182 params + repeated measures we do not have; "
                    "this form has one."),
        P("issue_taxonomy_source", "opinion_model", "Source of opinion dimensions (outer-loop switch)",
          "hand_built_14", "taxonomy", status="assumed", assumption_ref="A-03/A-08",
          rationale="Legibility outranks empirical separation (silhouette 0.014). Contested; "
                    "outer loop should also run louvain and pca_top variants."),
        P("k_directional_interpretation", "opinion_model",
          "GUARD: directional C entries are prevalence artifacts, never discoveries",
          False, "boolean", status="assumed", assumption_ref="A-05",
          rationale="Asymmetry fully explained by one prevalence vector (residual 6.66e-16)."),
        P("allow_negative_c_entries", "opinion_model",
          "GUARD: no negative entries in C", False, "boolean", status="assumed", assumption_ref="A-06",
          rationale="Negatives break row-stochasticity → interval invariance → [-2,+2] scale breaks."),
        P("k_fixed_from_data", "opinion_model",
          "GUARD: K is fixed from measured co-occurrence, never estimated", True, "boolean",
          status="assumed", assumption_ref="A-04",
          rationale="K measures the discursive field; estimation would launder it into cognition."),
        P("records_are_not_agents", "opinion_model",
          "GUARD: records are evidence about people, not agents", True, "boolean",
          status="assumed", assumption_ref="A-10",
          rationale="Reification quarantine between the empirical and world strata."),
        P("agent_population_n", "opinion_model", "Synthetic opinion-agent population",
          300, "count", status="free", range_low=250, range_high=500, distribution="hierarchical",
          sweep=True, assumption_ref="A-07",
          rationale="Traits sampled hierarchically from the 65 perception records; N swept."),
        P("w_backbone_threshold", "opinion_model", "SDSM backbone significance threshold for W",
          0.05, "p-value", status="free", range_low=0.01, range_high=0.20,
          distribution="uniform(sweep)", sweep=True, assumption_ref="A-09",
          rationale="W inferred from documentary affiliation, not observed; threshold unverified."),
        P("w_spatial_decay_km", "opinion_model", "Spatial gravity decay scale for W",
          10.0, "km", status="free", range_low=1.0, range_high=50.0,
          distribution="uniform(sweep)", sweep=True, assumption_ref="A-09",
          rationale="Distance decay of influence is plausible but unmeasured."),

        # — causal skeleton (design doc §4.2–4.5; all free = the honest unknowns) —
        P("gain_g1", "causal_skeleton", "L1: participation → trust loop gain",
          0.10, "trust/quarter per unit participation", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.2",
          rationale="Sign from perception testimony; magnitude unknown."),
        P("trust_threshold_rural", "causal_skeleton", "L2: min trust to join a session (rural)",
          0.62, "0–1 normalized trust", status="free", range_low=0.30, range_high=0.90,
          distribution="beta(5,3)", sweep=True, assumption_ref="design_doc §4.2",
          rationale="Tuned so simulated listen→cocreate rate matches the (weak) KPI anchor."),
        P("gain_g2", "causal_skeleton", "L4: prototypes → trust (demonstration at zone level)",
          0.20, "trust per prototype", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.2",
          rationale="Institution's own causal claims; magnitude unmeasured."),
        P("crowding_out_g", "causal_skeleton", "L3: reporting burden → capacity loss (Paperwork Trap)",
          0.20, "capacity loss per burden unit", status="free", range_low=0.0, range_high=0.6,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.3 (B1)",
          rationale="Pure hypothesis. Above 0.3 the B1 loop dominates — the trap threshold."),
        P("recording_cost", "causal_skeleton", "L5: recording activity → reporting burden",
          0.05, "burden per record", status="free", range_low=0.0, range_high=0.3,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.3 (R3)",
          rationale="Feeds the documentation-funding loop; unmeasured."),
        P("fatigue_slope", "causal_skeleton", "M_fatigue: trust loss per meeting above threshold",
          0.25, "trust per excess meeting", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.5",
          rationale="Meeting-fatigue mechanism; magnitude assumed from facilitator anecdotes."),
        P("trust_gain_per_session", "causal_skeleton", "M_trust_presence: trust per repeated session",
          0.15, "trust per session", status="free", range_low=0.0, range_high=0.4,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.5",
          rationale="Requires same facilitator ≥3 sessions (context condition, not parameter)."),
        P("demo_effect_size", "causal_skeleton", "M_demonstration: trust gain for witnesses of a prototype",
          0.20, "trust", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.5",
          rationale="Observational learning mechanism; magnitude unmeasured."),
        P("fatigue_meeting_threshold", "causal_skeleton", "M_fatigue activation threshold",
          4.0, "meetings/quarter/person", status="free", range_low=2.0, range_high=6.0,
          distribution="uniform(sweep)", sweep=True, assumption_ref="design_doc §4.5",
          rationale="Where fatigue switches on."),
        # — promoted from adjudicated candidates (mapping 2026-10-28) —
        P("care_burden_g", "causal_skeleton", "L6: care/transport burden -> women's participation",
          0.15, "participation loss per burden unit", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True,
          assumption_ref="adjudication 2026-10-28 (promoted candidate care_burden)",
          rationale="Relation from 5 reviewed claims; SIGN OWNER-SET -1 (direction not stated in corpus - A-05 flag, cand_014 states +1 for men's participation); magnitude unmeasured."),
        P("gender_constraints_g", "causal_skeleton", "L7: gender constraints -> women's participation",
          0.15, "participation loss per constraint unit", status="free", range_low=0.0, range_high=0.5,
          distribution="uniform(sweep)", sweep=True,
          assumption_ref="adjudication 2026-10-28 (promoted candidate gender_constraints)",
          rationale="Sign -1 STATED by batch_07:35 (inhibiting verb); magnitude unmeasured."),
        P("key_person_risk", "causal_skeleton", "M_key_person: delivery loss when the sole promoter is unavailable",
          0.30, "capacity loss (0-1)", status="free", range_low=0.0, range_high=1.0,
          distribution="uniform(sweep)", sweep=True,
          assumption_ref="adjudication 2026-10-28 (promoted candidate key_person)",
          rationale="One supporting claim (batch_18:70, stated +1 dependency->vulnerability); magnitude assumed, unmeasured."),
        # — employment spine (2026-10-31): the decision object's primary outcome —
        P("employment_transition_g", "causal_skeleton",
          "E1: package support -> paid work at 12 months",
          0.18, "transition probability per supported person", status="free",
          range_low=0.0, range_high=0.50, distribution="uniform(sweep)", sweep=True,
          assumption_ref="employment spine design 2026-10-31; synthetic cohort",
          rationale="Synthetic cohort contrast. No qualifying corpus claim measures a paid-work transition; the value is an invented planning magnitude, not an estimate."),
        P("job_quality_g", "causal_skeleton",
          "E2: paid work at 12 months -> job quality",
          0.20, "quality index per paid-work transition", status="free",
          range_low=0.0, range_high=0.50, distribution="uniform(sweep)", sweep=True,
          assumption_ref="employment spine design 2026-10-31; synthetic quality layer",
          rationale="Synthetic extension of the paid-work outcome; no measured link between transition and quality exists in the corpus."),
        P("care_burden_employment_g", "causal_skeleton",
          "E3: care/transport burden -> paid work at 12 months",
          0.12, "transition loss per burden unit", status="free",
          range_low=0.0, range_high=0.40, distribution="uniform(sweep)", sweep=True,
          assumption_ref="employment spine design 2026-10-31; synthetic extension of L6",
          rationale="Synthetic extension of L6 to the paid-work outcome. The corpus supports a participation relation, not a measured employment-transition magnitude."),
        P("gender_constraints_employment_g", "causal_skeleton",
          "E4: gender constraints -> paid work at 12 months",
          0.12, "transition loss per constraint unit", status="free",
          range_low=0.0, range_high=0.40, distribution="uniform(sweep)", sweep=True,
          assumption_ref="employment spine design 2026-10-31; synthetic extension of L7",
          rationale="Synthetic extension of L7 to the paid-work outcome. The corpus supports a participation relation, not a measured employment-transition magnitude."),

        # — guards live in registry.py GUARDS; mirrored here for visibility —
        P("snapshot_pinned", "observation_process", "Measured-fact snapshot every calibration cites",
          SNAPSHOT, "timestamp", status="assumed", assumption_ref="design_doc §3 L0",
          rationale="All calibration_source pointers reference this snapshot; bump on data refresh."),
    ]


# ─── Causal skeleton tables (design doc §4, v0 hypothesis) ───────────────────

def seed_skeleton() -> None:
    out = HERE / "data"
    out.mkdir(parents=True, exist_ok=True)

    pd.DataFrame([
        {"variable_id": "v_trust_zone",           "name": "resident trust in program (per zone)", "kind": "stock", "unit": "0-1", "measured_in_reality": "proxy: 65 perceptions"},
        {"variable_id": "v_women_participation",  "name": "women joining sessions",               "kind": "flow",  "unit": "count/quarter", "measured_in_reality": "yes - KPIs"},
        {"variable_id": "v_org_capacity",         "name": "partner NGO delivery capacity",        "kind": "stock", "unit": "0-1", "measured_in_reality": "weakly - KPI fields"},
        {"variable_id": "v_documented_records",   "name": "records the org writes",               "kind": "flow",  "unit": "count/quarter", "measured_in_reality": "yes - 243/3/10 asymmetry"},
        {"variable_id": "v_prototype_births",     "name": "prototypes created",                   "kind": "flow",  "unit": "count/quarter", "measured_in_reality": "yes - protots: 11"},
        {"variable_id": "v_reporting_burden",     "name": "reporting effort per quarter",         "kind": "flow",  "unit": "0-1", "measured_in_reality": "no"},
        # — promoted from adjudicated candidates (mapping 2026-10-28, registry v2) —
        {"variable_id": "v_care_burden",        "name": "care & transport burden limiting women's time", "kind": "stock", "unit": "0-1", "measured_in_reality": "no - claims only (5 verbatims, mapped 2026-10-28)"},
        {"variable_id": "v_gender_constraints", "name": "gender-based constraints (violence, economic control)", "kind": "stock", "unit": "0-1", "measured_in_reality": "no - claims only (2 verbatims, mapped 2026-10-28)"},
        # — employment spine (2026-10-31): primary outcome and its quality extension —
        {"variable_id": "v_package_support",    "name": "people receiving a funded package", "kind": "flow", "unit": "count/quarter", "measured_in_reality": "yes - programme intake (not yet linked to outcomes)"},
        {"variable_id": "v_paid_work_12m",      "name": "people in paid work 12 months after support entry", "kind": "flow", "unit": "count/quarter", "measured_in_reality": "no - synthetic baseline/endline cohort only"},
        {"variable_id": "v_job_quality",        "name": "quality of paid work at 12 months", "kind": "stock", "unit": "0-1", "measured_in_reality": "no - synthetic quality layer only"},
    ]).to_csv(out / "skeleton_variables.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"link_id": "L1", "from": "v_women_participation", "to": "v_trust_zone",        "sign": +1, "lag_quarters": 1, "parameter_id": "gain_g1",               "evidence_basis": "testimony (perceptions)"},
        {"link_id": "L2", "from": "v_trust_zone",          "to": "v_women_participation", "sign": +1, "lag_quarters": 1, "parameter_id": "trust_threshold_rural", "evidence_basis": "tuned to KPI rate"},
        {"link_id": "L3", "from": "v_reporting_burden",   "to": "v_org_capacity",       "sign": -1, "lag_quarters": 2, "parameter_id": "crowding_out_g",        "evidence_basis": "free (hypothesis)"},
        {"link_id": "L4", "from": "v_prototype_births",   "to": "v_trust_zone",         "sign": +1, "lag_quarters": 1, "parameter_id": "gain_g2",               "evidence_basis": "institutional causal claims"},
        {"link_id": "L5", "from": "v_documented_records", "to": "v_reporting_burden",   "sign": +1, "lag_quarters": 0, "parameter_id": "recording_cost",        "evidence_basis": "free"},
        # — promoted 2026-10-28 (registry v2): signs per A-05, provenance in evidence_basis —
        {"link_id": "L6", "from": "v_care_burden",        "to": "v_women_participation", "sign": -1, "lag_quarters": 1, "parameter_id": "care_burden_g",         "evidence_basis": "5 claims reviewed 2026-10-28; SIGN OWNER-SET -1 (corpus states relation, not direction - A-05 flag; cand_014 states +1 for men's participation)"},
        {"link_id": "L7", "from": "v_gender_constraints", "to": "v_women_participation", "sign": -1, "lag_quarters": 1, "parameter_id": "gender_constraints_g",  "evidence_basis": "2 claims reviewed 2026-10-28; sign -1 STATED (inhibiting verb, batch_07:35)"},
        # — employment spine (2026-10-31): no qualifying corpus claims; explicit synthetic assumptions —
        {"link_id": "E1", "from": "v_package_support",     "to": "v_paid_work_12m",      "sign": +1, "lag_quarters": 2, "parameter_id": "employment_transition_g", "evidence_basis": "SYNTHETIC assumption 2026-10-31 (cohort contrast); no qualifying corpus claims"},
        {"link_id": "E2", "from": "v_paid_work_12m",       "to": "v_job_quality",        "sign": +1, "lag_quarters": 1, "parameter_id": "job_quality_g",           "evidence_basis": "SYNTHETIC assumption 2026-10-31; no measured transition-to-quality link"},
        {"link_id": "E3", "from": "v_care_burden",         "to": "v_paid_work_12m",      "sign": -1, "lag_quarters": 1, "parameter_id": "care_burden_employment_g", "evidence_basis": "SYNTHETIC extension of L6 2026-10-31; no paid-work claims in corpus"},
        {"link_id": "E4", "from": "v_gender_constraints",  "to": "v_paid_work_12m",      "sign": -1, "lag_quarters": 1, "parameter_id": "gender_constraints_employment_g", "evidence_basis": "SYNTHETIC extension of L7 2026-10-31; no paid-work claims in corpus"},
    ]).to_csv(out / "skeleton_links.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"loop_id": "R1_trust_participation", "links": "L1,L2",  "character": "the growth engine; tipping point where gain product crosses 1", "control_parameter": "gain_g1"},
        {"loop_id": "R2_success_trust",       "links": "L4,L1",  "character": "prototypes -> visible success -> trust -> participation",      "control_parameter": "gain_g2"},
        {"loop_id": "B1_paperwork_trap",      "links": "L3,L1",  "character": "reporting strangles delivery while dashboards stay green",      "control_parameter": "crowding_out_g"},
        {"loop_id": "R3_documentation_funding", "links": "L5",   "character": "what gets recorded gets funded gets recorded",                  "control_parameter": "recording_cost"},
    ]).to_csv(out / "skeleton_loops.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"mechanism_id": "M_trust_presence",  "name": "trust via repeated presence",   "context_condition": "rural + same facilitator >= 3 sessions", "triggers": "+0.15 trust/session", "outcome_pattern": "participation up after lag", "parameter_id": "trust_gain_per_session"},
        {"mechanism_id": "M_demonstration",   "name": "seeing peers succeed",          "context_condition": "any zone, prototype visible nearby",     "triggers": "+0.20 trust for witnesses", "outcome_pattern": "participation spike", "parameter_id": "demo_effect_size"},
        {"mechanism_id": "M_fatigue",         "name": "meeting fatigue",               "context_condition": "> threshold meetings/quarter/person",  "triggers": "-0.25 trust", "outcome_pattern": "withdrawal", "parameter_id": "fatigue_slope"},
        # — promoted 2026-10-28 (registry v2), rides on v_org_capacity —
        {"mechanism_id": "M_key_person",      "name": "single-promoter dependency",    "context_condition": "zone served by exactly one technical promoter", "triggers": "promoter unavailable / leaves", "outcome_pattern": "delivery stalls; v_org_capacity drops", "parameter_id": "key_person_risk"},
    ]).to_csv(out / "skeleton_mechanisms.csv", index=False, encoding="utf-8-sig")

    print(f"  skeleton tables -> {out}\\skeleton_{{variables,links,loops,mechanisms}}.csv")


def validate_skeleton_polarity() -> list[str]:
    """Loop polarity is COMPUTED from link signs (design doc §4.3), not asserted."""
    out = HERE / "data"
    links = pd.read_csv(out / "skeleton_links.csv").set_index("link_id")
    loops = pd.read_csv(out / "skeleton_loops.csv")
    errors = []
    for _, loop in loops.iterrows():
        ids = [s.strip() for s in str(loop["links"]).split(",")]
        signs = [int(links.loc[i, "sign"]) for i in ids]
        neg = sum(1 for s in signs if s < 0)
        computed = "balancing" if neg % 2 else "reinforcing"
        declared = "reinforcing" if str(loop["loop_id"]).startswith("R") else "balancing"
        if computed != declared:
            errors.append(f"{loop['loop_id']}: declared {declared} but signs give {computed}")
    return errors


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Seeding parameter registry (MODEL_ASSUMPTIONS §3 + design doc §4)...")
    params: list[Parameter] = []
    params += calibrate_doc_propensity()
    params.append(calibrate_perception_composition())
    params.append(calibrate_listen_to_cocreate())
    params.append(calibrate_k_smoothing())
    params += static_rows()

    reg = ParameterRegistry(version=REGISTRY_VERSION, created_utc=_utcnow(), parameters=params)
    errors = reg.validate()
    if errors:
        print("SEED FAILED — validation errors:")
        for e in errors:
            print(f"  ✗ {e}")
        raise SystemExit(1)
    reg.save()
    print(reg.summary())
    print("  ✓ registry saved")

    seed_skeleton()
    polarity_errors = validate_skeleton_polarity()
    if polarity_errors:
        print("SKELETON POLARITY ERRORS:")
        for e in polarity_errors:
            print(f"  ✗ {e}")
        raise SystemExit(2)
    print("  ✓ loop polarity consistent with link signs")


if __name__ == "__main__":
    main()
