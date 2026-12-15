"""Seeded generator: five synthetic field-instrument stand-ins (M1 rehearsal).

Each table is generated AS IF produced by a real, named field instrument
(spec + obtainability + cost: FIELD_INSTRUMENTS.md). Instrument biases are
baked in on purpose ("fingerprint"): survey non-response, social-desirability
on post-items, register rows with missing inviter, zone-level sample shortfalls.

Outputs (windtunnel/rehearsal/out/):
  attendance_panel.csv  session registers (first-time/returning + inviter column)
  trust_survey.csv      5-item pre/post survey, 30 attender + 10 non-attender/zone
  forms_audit.csv       forms time-audit per partner, 8 weeks
  learning_roster.csv   two-mode learning-exchange roster (Julia's loops as instrument)
  adoption_records.csv  institutionalization document scan
  ground_truth.json     the known parameters - pipeline.py never reads this
  manifest.json         schema, n, seed, fingerprints

GUARD (design doc 2.2 / A-10): everything here sits below the epistemic cut,
tagged synthetic_instrument. No real names, no real org names, no testimony
text. Persons carry traits sampled from the real aggregate distribution only.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261021
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

ZONES = ["necocli", "bogota", "cartagena"]
ZONE_W = [0.55, 0.25, 0.20]            # roster composition - chosen, not measured
ZONE_TRUTH_TRUST = {"necocli": 0.45, "bogota": 0.30, "cartagena": 0.55}  # chosen
GENDER_W = [0.80, 0.20]                # real anchor: 52W/13M in the 65 profiles
AGE_BRACKETS = ["<20", "20-29", "30-39", "40-49", "50-65", ">65"]
AGE_W = [2 / 65, 10 / 65, 15 / 65, 14 / 65, 20 / 65, 4 / 65]      # real anchor
OCCUPATIONS = ["campo", "turismo", "produccion_alimentos", "autonomo", "servicios", "estudiante"]
OCC_W = np.array([24, 13, 12, 9, 5, 1]) / 64                      # real anchor

PERSONS = 300                 # matches agent_population_n (registry, free)
QUARTERS = ["2026Q1", "2026Q2", "2026Q3"]
SESSIONS_PER_QTR = 8

# Registry-anchored truth (values = the registry's free priors; the rehearsal
# tests whether the INSTRUMENT recovers a known value, it does not calibrate it)
TRUST_GAIN_PER_SESSION = 0.15   # trust_gain_per_session
FATIGUE_THRESHOLD = 4           # fatigue_meeting_threshold
CROWDING_OUT_G = 0.2            # crowding_out_g
RECORDING_COST = 0.05           # recording_cost (skeleton burden units / instance)

# Instrument-design truth (chosen, documented as such)
RECORD_HOURS = 0.5              # audit-measured hours per recorded instance
P_REFERRAL = 0.45               # invitation probability for a first-timer
P_ATT_IF_INVITED = 0.55         # first-timer attends when invited
P_ATT_WALKIN = 0.25             # first-timer attends without invitation
MISSING_INVITER = 0.08          # register rows where inviter is not recorded
NON_RESPONSE = 0.15             # post-survey non-response
SD_BIAS = 0.07                  # social desirability on post items (0-1 scale)
ROSTER_TIE_P = {"thematic": 0.35, "infrastructure": 0.25, "institutional": 0.15, "funding": 0.12}
FUNDING_HUB = "org_a"           # 0.7 of funding ties point here (funder-linked org)
FUNDING_HUB_P = 0.70
ADOPTION_RATE = 0.18

FINGERPRINTS = {
    "trust_survey": (f"non-response {NON_RESPONSE:.0%}; post items inflated +{SD_BIAS} "
                     f"(social desirability); zone sample = min(30, reachable pool)"),
    "trust_panel": ("instrument v2: waves 1-3 in-person (complete); final wave 15% "
                    "non-response; final wave probes saturation at full exposure"),
    "attendance_panel": (f"inviter missing on {MISSING_INVITER:.0%} of first-time rows; "
                         "invitation effect on attendance modeled (0.55 vs 0.25)"),
    "forms_audit": "self-reported hours (no external validator)",
    "learning_roster": (f"recall-limited: ties reported, not observed; funding ties "
                        f"concentrated on {FUNDING_HUB}"),
    "adoption_records": "document scan only - informal adoption invisible",
}


def _persons(rng: np.random.Generator) -> pd.DataFrame:
    zone = rng.choice(ZONES, PERSONS, p=ZONE_W)
    trust = [ZONE_TRUTH_TRUST[z] + rng.normal(0, 0.12) for z in zone]
    trust = np.clip(trust, 0.05, 0.95)
    # reachability: invitation-network / care constraints; also trust-dependent
    reach_p = np.clip(0.15 + 1.6 * (trust - 0.25), 0.05, 0.95)
    reachable = rng.random(PERSONS) < reach_p
    return pd.DataFrame({
        "person_id": [f"syn_p{i:03d}" for i in range(PERSONS)],
        "zone": zone,
        "gender": rng.choice(["woman", "man"], PERSONS, p=GENDER_W),
        "age_bracket": rng.choice(AGE_BRACKETS, PERSONS, p=AGE_W),
        "occupation": rng.choice(OCCUPATIONS, PERSONS, p=OCC_W),
        "_trust": trust,              # unobserved in reality - lives only in the DGP
        "_reachable": reachable,
    })


def _score(rng: np.random.Generator, latent: float) -> float:
    """5-item Likert battery scored 1-5; person + item noise around latent trust."""
    return float(np.clip(round(5 * np.clip(latent + rng.normal(0, 0.25), 0, 1)), 1, 5))


def _attendance_panel(rng: np.random.Generator, persons: pd.DataFrame) -> pd.DataFrame:
    trust_of = dict(zip(persons.person_id, persons._trust))
    reachable = dict(zip(persons.person_id, persons._reachable))
    rows, session_no, ever = [], 0, set()
    attended_q: dict[str, int] = {}
    for q in QUARTERS:
        attended_q = {pid: 0 for pid in persons.person_id}   # within-quarter count
        for z in ZONES:
            pool = persons[persons.zone == z]
            for _ in range(SESSIONS_PER_QTR):
                session_no += 1
                sid = f"syn_s{session_no:03d}"
                for _, p in pool.iterrows():
                    pid = p.person_id
                    if not reachable[pid]:
                        continue                            # never in the network
                    k = attended_q[pid]
                    is_first = pid not in ever
                    invited = bool(rng.random() < P_REFERRAL) if is_first else None
                    if is_first:
                        base = P_ATT_IF_INVITED if invited else P_ATT_WALKIN
                    else:
                        base = 0.45
                    base *= 1 + 1.5 * (trust_of[pid] - 0.45)  # trust also drives joining
                    if k >= FATIGUE_THRESHOLD:                # fatigue fingerprint
                        base *= 0.30
                    if rng.random() < np.clip(base, 0.02, 0.95):
                        inviter = None
                        if is_first and invited:
                            inviter = f"syn_p{int(rng.integers(0, PERSONS)):03d}"
                            if rng.random() < MISSING_INVITER:   # missing inviter
                                inviter = None
                        rows.append({"session_id": sid, "zone": z, "quarter": q,
                                     "person_id": pid, "first_time": is_first,
                                     "invited_by": inviter, "within_qtr_sofar": k})
                        attended_q[pid] = k + 1
                        ever.add(pid)
    return pd.DataFrame(rows)


def _trust_survey(rng: np.random.Generator, persons: pd.DataFrame,
                  panel: pd.DataFrame) -> pd.DataFrame:
    """n_sessions comes from the register (a survey would ask; not re-drawn)."""
    counts = panel.groupby("person_id").size()
    rows = []
    for zone in ZONES:
        pool = persons[persons.zone == zone].copy()
        pool["n"] = pool.person_id.map(counts).fillna(0).astype(int)
        attenders = pool[pool.n > 0]
        non = pool[pool.n == 0]
        grp_a = attenders.iloc[rng.choice(len(attenders), min(30, len(attenders)), replace=False)]
        grp_n = non.iloc[rng.choice(len(non), min(10, len(non)), replace=False)]
        for grp, attended in [(grp_a, True), (grp_n, False)]:
            for _, p in grp.iterrows():
                n = int(p.n) if attended else 0
                pre = [_score(rng, p["_trust"]) for _ in range(5)]
                if attended:
                    post = [_score(rng, p["_trust"] + TRUST_GAIN_PER_SESSION * n + SD_BIAS)
                            for _ in range(5)]
                    if rng.random() < NON_RESPONSE:      # non-response fingerprint
                        post = [np.nan] * 5
                else:
                    post = [np.nan] * 5                  # never attended => no post wave
                rows.append({"person_id": p.person_id, "zone": zone,
                             "attended_session": attended, "n_sessions": n,
                             **{f"pre_i{j}": v for j, v in enumerate(pre, 1)},
                             **{f"post_i{j}": v for j, v in enumerate(post, 1)}})
    return pd.DataFrame(rows)


def _trust_panel(rng: np.random.Generator, persons: pd.DataFrame,
                 panel: pd.DataFrame) -> pd.DataFrame:
    """Instrument v2: baseline + a wave after EACH of the first 3 attendances
    (in-field, complete) + one final wave at full exposure (15% non-response,
    deliberately probes saturation). Redesigned after v1 could not recover the
    per-session gain - see FIELD_INSTRUMENTS.md iteration history."""
    counts = panel.groupby("person_id").size()
    rows = []
    for zone in ZONES:
        pool = persons[persons.zone == zone].copy()
        pool["n"] = pool.person_id.map(counts).fillna(0).astype(int)
        attenders = pool[pool.n > 0]
        non = pool[pool.n == 0]
        grp_a = attenders.iloc[rng.choice(len(attenders), min(30, len(attenders)), replace=False)]
        grp_n = non.iloc[rng.choice(len(non), min(10, len(non)), replace=False)]
        for _, p in grp_a.iterrows():
            base = {"person_id": p.person_id, "zone": zone}
            rows.append({**base, "wave": 0, "n_at_wave": 0,
                         **{f"item_{j}": _score(rng, p["_trust"]) for j in range(1, 6)}})
            for k in range(1, min(3, int(p.n)) + 1):
                rows.append({**base, "wave": k, "n_at_wave": k,
                             **{f"item_{j}": _score(rng, p["_trust"]
                                                    + TRUST_GAIN_PER_SESSION * k + SD_BIAS)
                                for j in range(1, 6)}})
            if rng.random() >= NON_RESPONSE:   # final-wave non-response
                rows.append({**base, "wave": "final", "n_at_wave": int(p.n),
                             **{f"item_{j}": _score(rng, p["_trust"]
                                                    + TRUST_GAIN_PER_SESSION * int(p.n) + SD_BIAS)
                                for j in range(1, 6)}})
        for _, p in grp_n.iterrows():
            rows.append({"person_id": p.person_id, "zone": zone, "wave": 0, "n_at_wave": 0,
                         **{f"item_{j}": _score(rng, p["_trust"]) for j in range(1, 6)}})
    return pd.DataFrame(rows)


def _forms_audit(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for org in ["org_a", "org_b", "org_c", "org_d", "org_e"]:
        for wk in range(1, 9):
            records = int(rng.poisson(30))
            form_hours = 4 + RECORD_HOURS * records + rng.normal(0, 1.5)   # ~19h @30 rec
            delivery = 1 - CROWDING_OUT_G * (form_hours / 20) + rng.normal(0, 0.03)
            rows.append({"partner_id": org, "week": wk, "records_written": records,
                         "form_hours": round(max(form_hours, 0.5), 2),
                         "delivery_ratio": round(float(np.clip(delivery, 0.3, 1.2)), 3)})
    return pd.DataFrame(rows)


def _learning_roster(rng: np.random.Generator, persons: pd.DataFrame) -> pd.DataFrame:
    orgs = ["org_a", "org_b", "org_c", "org_d", "org_e"]
    themes = ["cuidados", "alimentos", "turismo", "formativo"]
    tie_types = ["thematic", "infrastructure", "institutional"]
    tie_p = np.array([ROSTER_TIE_P[t] for t in tie_types]) / 0.75
    respondents = persons.sample(120, random_state=SEED)
    rows = []
    for _, r in respondents.iterrows():
        own = rng.choice(orgs)
        for alter in [o for o in orgs if o != own]:
            u = rng.random()
            if u < ROSTER_TIE_P["funding"]:
                target = FUNDING_HUB if rng.random() < FUNDING_HUB_P else alter
                rows.append({"tie_type": "funding", "respondent_id": r.person_id,
                             "respondent_org": own, "alter_org": target, "theme": None})
            elif u < sum(ROSTER_TIE_P.values()):
                ttype = str(rng.choice(tie_types, p=tie_p))
                rows.append({"tie_type": ttype, "respondent_id": r.person_id,
                             "respondent_org": own, "alter_org": alter,
                             "theme": str(rng.choice(themes)) if ttype == "thematic" else None})
    return pd.DataFrame(rows)


def _adoption_records(rng: np.random.Generator) -> pd.DataFrame:
    kinds = ["budget_line", "job_description", "policy_doc"]
    rows, n = [], 0
    for org in ["org_a", "org_b", "org_c", "org_d", "org_e"]:
        for _ in range(24):
            n += 1
            rows.append({"doc_id": f"syn_d{n:03d}", "partner_id": org,
                         "doc_kind": rng.choice(kinds), "quarter": rng.choice(QUARTERS),
                         "adopted": bool(rng.random() < ADOPTION_RATE)})
    return pd.DataFrame(rows)


def main() -> None:
    rng = np.random.default_rng(SEED)
    OUT.mkdir(exist_ok=True)
    persons = _persons(rng)
    panel = _attendance_panel(rng, persons)          # register first: survey reads it
    tables = {
        "trust_survey": _trust_survey(rng, persons, panel),
        # separate stream (SEED+1): adding v2 must not shift the v1 tables
        "trust_panel": _trust_panel(np.random.default_rng(SEED + 1), persons, panel),
        "attendance_panel": panel,
        "forms_audit": _forms_audit(rng),
        "learning_roster": _learning_roster(rng, persons),
        "adoption_records": _adoption_records(rng),
    }
    for name, df in tables.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:<20} {len(df):>6} rows")

    # derived referral share among observed first-timers (invitation effect + missingness)
    share = P_REFERRAL * P_ATT_IF_INVITED
    share = share / (share + (1 - P_REFERRAL) * P_ATT_WALKIN) * (1 - MISSING_INVITER)
    truth = {
        "_tag": "synthetic_instrument - below the epistemic cut, never calibration evidence",
        "seed": SEED,
        "zone_trust": ZONE_TRUTH_TRUST,
        "trust_gain_per_session": TRUST_GAIN_PER_SESSION,
        "sd_bias": SD_BIAS,
        "fatigue_threshold": FATIGUE_THRESHOLD,
        "p_referral_true": P_REFERRAL,
        "p_referral_after_fingerprint": round(share, 4),
        "missing_inviter": MISSING_INVITER,
        "crowding_out_g": CROWDING_OUT_G,
        "recording_cost_skeleton": RECORDING_COST,      # registry anchor, different unit
        "recording_cost_hours_per_record": RECORD_HOURS,
        "roster_tie_p": ROSTER_TIE_P,
        "funding_hub_share": FUNDING_HUB_P,
        "adoption_rate": ADOPTION_RATE,
    }
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    manifest = {"seed": SEED, "persons": PERSONS, "fingerprints": FINGERPRINTS,
                "tables": {k: {"rows": len(v), "cols": list(v.columns)} for k, v in tables.items()}}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nground truth + manifest written to {OUT}")


if __name__ == "__main__":
    main()
