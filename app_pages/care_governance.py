"""One bounded Mapping–Listening case, explicit option assumptions and review records.

All option consequences and worked follow-up observations are synthetic.
Document quotations and mapped organization IDs are source-derived.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

import perception_analysis as pa
from app_pages.care_example_model import CLAIMS, PILOT, load_budget, load_evidence, pilot_bounds, scenario_result
from app_pages.experiment_model import DEFAULTS as OPINION_DEFAULTS, MODEL_VERSION, simulate
from file_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
RECORDS_DIR = ROOT / "analysis/governance_cases/CARE-NECOCLI-001"
CASE_ID = "CARE-NECOCLI-001"
VERSION = "care-governance-1"
QUESTION = "Should a care-and-access pilot be developed, or would timing and transport changes be a better first response?"
ACTORS = {
    "external_entity:78": "ASITAPUR", "external_entity:80": "ACAMCOPAZ",
    "external_entity:79": "ECOSOSTENIBLE",
}
OPTIONS = {"O0": "Usual access", "O1": "Timing, coordination & transport", "O2": "Care + timing & transport"}
HYPOTHESES = {
    "care": {
        "label": "Care is a binding participation barrier",
        "evidence": "The listening report explicitly describes care/time barriers and names three associations.",
        "challenge": "No count of excluded women, chosen care arrangement or care-provider capacity is established.",
        "test": "Ask attendees and non-attendees separately about care, timing and transport; inspect actual uptake.",
        "access": {"O0": 0., "O1": .06, "O2": .15},
        "work_multiplier": {"O0": 0., "O1": .30, "O2": 1.},
    },
    "coordination": {
        "label": "Timing and transport explain much of the access problem",
        "evidence": "The report identifies time constraints; recorded account #15 also describes road/access problems.",
        "challenge": "The account is undated and is not linked to the women discussed in the care report. This is a competing hypothesis.",
        "test": "Compare rescheduling/transport with the added care offer; record which barrier each participant identifies.",
        "access": {"O0": 0., "O1": .12, "O2": .12},
        "work_multiplier": {"O0": 0., "O1": .80, "O2": .80},
    },
    "market": {
        "label": "Market and capital constraints limit the employment benefit",
        "evidence": "Account #15 describes sales, prices, capital, connectivity and road constraints.",
        "challenge": "Improving access may help participation without producing additional paid work. One account does not establish prevalence.",
        "test": "Measure completion and paid work separately; record market access, other support and earnings.",
        "access": {"O0": 0., "O1": .10, "O2": .15},
        "work_multiplier": {"O0": 0., "O1": 0., "O2": 0.},
    },
}
DEFAULT_CONFIG = {"hypothesis": "care", "missing_case": "Central", "cost_case": "Base",
                  "delivery": .75, "responsiveness": .30, "expectation_penalty": .20,
                  "feedback": .10, "communication_factor": 1., "lag": 1, "quarters": 4}
DEFAULT_CRITERIA = {"min_completion_gain": .10, "min_followup": .90, "min_fairness_change": 0.,
                    "employment_bound_must_be_positive": True}
ILLUSTRATIVE_OBSERVATIONS = {
    "basis": "synthetic_worked_followup", "assigned_usual": 60, "assigned_support": 60,
    "completed_usual": 24, "completed_support": 38,
    "followup_usual": 48, "followup_support": 50,
    "work_usual": 16, "work_support": 23,
    "fairness_before": .45, "fairness_after": .40, "matched_opinion_responses": 20,
}


def evidence_snapshot():
    paths = ["analysis/semantic_evidence.csv", "analysis/hypergraph_nodes.csv", "raw/perceptions.json",
             "raw/session-listenings.json", "raw/session-cocreations.json", "financial_layer/data/packages.csv",
             "financial_layer/data/cost_lines.csv", "app_pages/experiment_model.py",
             "app_pages/care_example_model.py", "app_pages/care_governance.py",
             "semantic_pipeline/care_bridge.py", "semantic_pipeline/care_comparison.py"]
    return {p: fingerprint(ROOT / p) for p in paths}


def case_material():
    evidence = load_evidence()
    for row in evidence.itertuples():
        page = ROOT / "pdf_text" / Path(row.source_pdf).stem / f"page_{int(row.source_page):04}.txt"
        if " ".join(row.source_sentence.split()) not in " ".join(page.read_text(encoding="utf-8").split()):
            raise ValueError(f"Case quotation no longer matches its source page: {row.claim_id}")
    mention = evidence.loc[evidence.claim_id.eq("batch_03_p24-35:75"), "source_sentence"].iloc[0]
    if not all(name in mention for name in ACTORS.values()):
        raise ValueError("The curated organization mentions no longer match the listening passage")
    nodes = pd.read_csv(ROOT / "analysis/hypergraph_nodes.csv")
    mapped = nodes[nodes.node_id.isin(ACTORS)].copy()
    if set(mapped.node_id) != set(ACTORS):
        raise ValueError("A curated case organization is missing from Mapping")
    account = pa.load_perceptions().set_index("record_id").loc[15].to_dict()
    dates = {}
    for endpoint, rid in [("session-listenings", 172), ("session-cocreations", 33)]:
        raw = json.loads((ROOT / "raw" / f"{endpoint}.json").read_text(encoding="utf-8"))["data"]
        dates[f"{endpoint}:{rid}"] = next(r["attributes"].get("date") for r in raw if r["id"] == rid)
    return evidence, mapped, account, dates


def validate_config(config):
    if set(config) != set(DEFAULT_CONFIG) or config["hypothesis"] not in HYPOTHESES:
        raise ValueError("Unsupported case configuration")
    if config["missing_case"] not in ["Cautious", "Central", "Favourable"] or config["cost_case"] not in ["Low", "Base", "High"]:
        raise ValueError("Unknown case sensitivity")
    for key in ["delivery", "responsiveness", "expectation_penalty", "feedback"]:
        if not isinstance(config[key], (float, int)) or not math.isfinite(config[key]) or not 0 <= config[key] <= 1:
            raise ValueError(f"Invalid {key}")
    if not isinstance(config["communication_factor"], (float, int)) or not math.isfinite(config["communication_factor"]) or not 0 <= config["communication_factor"] <= 2:
        raise ValueError("Invalid communication factor")
    if type(config["lag"]) is not int or not 0 <= config["lag"] <= 4 or config["quarters"] != 4:
        raise ValueError("This case uses four quarters and a lag of zero to four quarters")


def option_parameters(config, option):
    validate_config(config)
    if option not in OPTIONS:
        raise ValueError("Unknown option")
    p = dict(OPINION_DEFAULTS)
    p.update({k: config[k] for k in ["delivery", "responsiveness", "expectation_penalty", "feedback", "lag", "quarters"]})
    p["access"] = HYPOTHESES[config["hypothesis"]]["access"][option]
    p["communication"] = {"O0": 0., "O1": .05, "O2": .10}[option] * config["communication_factor"]
    return p


def option_results(config):
    validate_config(config)
    package, cash = load_budget()
    scale = float(package[f"cost_{config['cost_case'].lower()}_cop"]) / float(package.cost_base_cop)
    without_care_allowance = float(cash.loc[~cash.description.eq("Care and access support"), "amount_base_cop"].sum())
    grants = {"O0": 0., "O1": without_care_allowance * scale, "O2": float(package[f"cost_{config['cost_case'].lower()}_cop"])}
    base_work = scenario_result(config["missing_case"], grants["O2"])["additional_work"]
    lower, upper = pilot_bounds()
    rows, trajectories = [], []
    for option in OPTIONS:
        params = option_parameters(config, option)
        t = simulate(params)
        t["option"] = option
        trajectories.append(t)
        end = t[t.quarter.eq(4)]
        deltas = {}
        for group, group_rows in end.groupby("perspective"):
            f = group_rows.set_index("arm")
            deltas[group] = {col: float(f.loc["Decision", col] - f.loc["Baseline", col])
                             for col in ["participation", "perceived_fairness"]}
        multiplier = HYPOTHESES[config["hypothesis"]]["work_multiplier"][option]
        work = base_work * multiplier
        rows.append({"option": option, "name": OPTIONS[option], "grant_cop": grants[option],
                     "modeled_additional_work": work, "work_low": lower * 60 * multiplier,
                     "work_high": upper * 60 * multiplier,
                     "grant_per_modeled_work": grants[option] / work if work > 0 else None,
                     "employment_multiplier": multiplier,
                     "participation_a_pp": 100 * deltas["Perspective A"]["participation"],
                     "fairness_a_pp": 100 * deltas["Perspective A"]["perceived_fairness"],
                     "fairness_b_pp": 100 * deltas["Perspective B"]["perceived_fairness"],
                     "evidence_status": "synthetic_assumptions"})
    return rows, pd.concat(trajectories, ignore_index=True)


def assess_review(criteria, observations):
    if set(criteria) != set(DEFAULT_CRITERIA):
        raise ValueError("Review criteria are incomplete")
    for name in ["min_completion_gain", "min_followup"]:
        if not isinstance(criteria[name], (float, int)) or not math.isfinite(criteria[name]) or not 0 <= criteria[name] <= 1:
            raise ValueError("Invalid review threshold")
    if not isinstance(criteria["min_fairness_change"], (float, int)) or not math.isfinite(criteria["min_fairness_change"]) or not -1 <= criteria["min_fairness_change"] <= 1:
        raise ValueError("Invalid fairness threshold")
    if type(criteria["employment_bound_must_be_positive"]) is not bool:
        raise ValueError("The employment-bound requirement must be true or false")
    if observations is None:
        return {"status": "Pending observations", "checks": [], "recommendation": "Collect the planned evidence; no outcome review has occurred."}
    o = observations
    if o.get("basis") != "synthetic_worked_followup":
        raise ValueError("This worked review accepts explicitly synthetic follow-up only")
    for arm in ["usual", "support"]:
        if not (0 < o[f"assigned_{arm}"] and 0 <= o[f"completed_{arm}"] <= o[f"assigned_{arm}"] and
                0 <= o[f"work_{arm}"] <= o[f"followup_{arm}"] <= o[f"assigned_{arm}"]):
            raise ValueError("Invalid follow-up counts")
    if not all(0 <= o[k] <= 1 for k in ["fairness_before", "fairness_after"]) or o["matched_opinion_responses"] <= 0:
        raise ValueError("Invalid illustrative opinion observations")
    completion = o["completed_support"] / o["assigned_support"] - o["completed_usual"] / o["assigned_usual"]
    followup = (o["followup_support"] + o["followup_usual"]) / (o["assigned_support"] + o["assigned_usual"])
    fairness = o["fairness_after"] - o["fairness_before"]
    low = o["work_support"] / o["assigned_support"] - (o["work_usual"] + o["assigned_usual"] - o["followup_usual"]) / o["assigned_usual"]
    high = (o["work_support"] + o["assigned_support"] - o["followup_support"]) / o["assigned_support"] - o["work_usual"] / o["assigned_usual"]
    checks = [
        {"question": "Completion gain", "value": completion, "threshold": criteria["min_completion_gain"], "passes": completion >= criteria["min_completion_gain"]},
        {"question": "Follow-up completeness", "value": followup, "threshold": criteria["min_followup"], "passes": followup >= criteria["min_followup"]},
        {"question": "Perceived-fairness change", "value": fairness, "threshold": criteria["min_fairness_change"], "passes": fairness + 1e-12 >= criteria["min_fairness_change"]},
        {"question": "Employment lower bound above zero", "value": low, "threshold": 0.,
         "passes": low > 0 if criteria["employment_bound_must_be_positive"] else True},
    ]
    failed = [c["question"] for c in checks if not c["passes"]]
    return {"status": "Revise before expansion" if failed else "Criteria met in this rehearsal",
            "checks": checks, "employment_bounds": [low, high],
            "recommendation": "Revise delivery and improve follow-up before considering expansion." if failed else
                              "Discuss continuation against the full budget and the remaining identification limits.",
            "failed_checks": failed}


def _seal(record):
    record = deepcopy(record)
    record.pop("record_id", None)
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False)
    record["record_id"] = hashlib.sha256(payload.encode()).hexdigest()[:20]
    return record


def validate_record(record):
    if not isinstance(record, dict) or record.get("case_id") != CASE_ID or record.get("schema_version") != VERSION:
        raise ValueError("Unsupported governance record")
    if record.get("record_id") != _seal(record)["record_id"]:
        raise ValueError("Record content does not match its ID")
    if record.get("kind") not in ["decision", "review"]:
        raise ValueError("Unknown record kind")
    if record.get("mode") not in ["research_draft", "worked_rehearsal"] or record.get("funding_authorization") is not False:
        raise ValueError("Only research drafts and worked rehearsals are supported")
    datetime.fromisoformat(record["created_utc"])
    if record["kind"] == "decision":
        for name in ["rationale", "responsible_role", "dissent", "interpretation_notes", "question", "open_conditions", "comparison"]:
            if name not in record:
                raise ValueError(f"Missing decision field: {name}")
        if record["selected_option"] not in OPTIONS or record["disposition"] not in ["Develop and price", "Conditional pilot", "Hold for evidence", "Stop"]:
            raise ValueError("Unknown decision option or disposition")
        validate_config(record["config"])
        assess_review(record["review_criteria"], None)
        if not isinstance(record["evidence"]["fingerprints"], dict):
            raise ValueError("Missing source/model fingerprints")
        for name in ["decision_date", "next_review", "outcome_checkpoint"]:
            date.fromisoformat(record[name])
    else:
        for name in ["parent_record_id", "reviewer_role", "conclusion", "assessment", "observations"]:
            if name not in record:
                raise ValueError(f"Missing review field: {name}")
        date.fromisoformat(record["review_date"])
        if record["assessment"] != assess_review(record["criteria_from_parent"], record["observations"]):
            raise ValueError("Saved assessment does not match the saved criteria and observations")
    return record


def decision_record(config, option, rationale, owner, dissent, decision_date, next_review,
                    criteria, disposition="Develop and price", *, interpretation_notes="", worked=False, created=None):
    if option not in OPTIONS or not rationale.strip() or not owner.strip():
        raise ValueError("Choose an option and provide a rationale and responsible role")
    if disposition not in ["Develop and price", "Conditional pilot", "Hold for evidence", "Stop"]:
        raise ValueError("Unknown disposition")
    if date.fromisoformat(next_review) < date.fromisoformat(decision_date):
        raise ValueError("Review date must not precede the decision date")
    assess_review(criteria, None)
    rows, _ = option_results(config)
    passages, actors, account, source_dates = case_material()
    source_columns = ["claim_id", "source_pdf", "source_page", "source_sentence", "source_endpoint", "source_record_id"]
    from semantic_pipeline.care_bridge import build_care_bridge
    from semantic_pipeline.care_comparison import compare_mechanisms
    return _seal({"schema_version": VERSION, "case_id": CASE_ID, "kind": "decision",
                  "mode": "worked_rehearsal" if worked else "research_draft",
                  "created_utc": created or datetime.now(timezone.utc).isoformat(),
                  "decision_date": decision_date, "next_review": next_review,
                  "outcome_checkpoint": (date.fromisoformat(decision_date) + timedelta(days=365)).isoformat(),
                  "question": QUESTION, "selected_option": option, "disposition": disposition,
                  "rationale": rationale.strip(), "responsible_role": owner.strip(), "dissent": dissent.strip(),
                  "interpretation_notes": interpretation_notes.strip(),
                  "config": deepcopy(config), "comparison": rows, "review_criteria": deepcopy(criteria),
                  "evidence": {"claim_ids": [c[0] for c in CLAIMS], "context_account_id": 15,
                               "mapping_actor_ids": list(ACTORS), "fingerprints": evidence_snapshot(),
                               "documentary_passages": passages[source_columns].to_dict("records"),
                               "source_record_dates": source_dates,
                               "mapped_organizations": actors[["node_id", "label"]].to_dict("records"),
                               "contrasting_account": {"record_id": 15, "event_date": None,
                                                       "challenges": account["retos_clean"], "aspirations": account["oportunidades_clean"]},
                               "curation_status": "desk-curated source connections; no participant validation",
                               "limits": "Three passages share one listening report; account 15 is undated and not linked to the same women."},
                  "semantic_model_bridge": build_care_bridge(config),
                  "mechanism_comparison": compare_mechanisms(config),
                  "opinion_model": MODEL_VERSION, "funding_authorization": False,
                  "open_conditions": ["Participant interpretation and care preferences", "Provider capacity and agreement",
                                      "Full budget including training and evaluation", "Follow-up and opinion measurement plan"]})


def review_record(parent, observations, reviewer, review_date, conclusion, *, next_question="", created=None):
    validate_record(parent)
    if parent["kind"] != "decision" or not reviewer.strip() or not conclusion.strip():
        raise ValueError("Review needs a decision, reviewer role and conclusion")
    if parent["selected_option"] != "O2":
        raise ValueError("The illustrative follow-up belongs to O2 only")
    if date.fromisoformat(review_date) < date.fromisoformat(parent["outcome_checkpoint"]):
        raise ValueError("The illustrative 12-month review must be dated after the outcome checkpoint")
    return _seal({"schema_version": VERSION, "case_id": CASE_ID, "kind": "review", "mode": "worked_rehearsal",
                  "created_utc": created or datetime.now(timezone.utc).isoformat(),
                  "parent_record_id": parent["record_id"], "review_date": review_date,
                  "reviewer_role": reviewer.strip(), "observations": deepcopy(observations),
                  "criteria_from_parent": deepcopy(parent["review_criteria"]),
                  "assessment": assess_review(parent["review_criteria"], observations),
                  "conclusion": conclusion.strip(), "next_mapping_listening_question": next_question.strip(),
                  "funding_authorization": False})


def worked_cycle():
    d = decision_record(DEFAULT_CONFIG, "O2", "Develop a care-and-access pilot because documentary evidence identifies a recurring barrier. "
                        "Resolve participant preferences, delivery capacity and full costs before any delivery commitment.",
                        "Programme coordination lead (illustrative role, unassigned)",
                        "Timing/transport may be enough; market constraints may prevent employment gains.",
                        "2026-11-01", "2026-12-01", DEFAULT_CRITERIA, "Conditional pilot", worked=True,
                        created="2026-11-01T00:00:00+00:00")
    r = review_record(d, ILLUSTRATIVE_OBSERVATIONS, "Evaluation lead (illustrative role, unassigned)", "2027-11-15",
                      "Keep the pilot at learning scale, investigate the fairness decline and recover missing follow-ups. "
                      "Do not infer a causal employment benefit or expand on completion gains alone.",
                      next_question="Why did perceived fairness fall despite higher completion? Whose accounts and work-status follow-ups are missing, and what delivery changes do participants prefer?",
                      created="2026-11-01T00:00:01+00:00")
    return {"case_id": CASE_ID, "status": "complete synthetic walkthrough; not an actual decision or review", "decision": d, "review": r}


def save_record(record, directory=None):
    validate_record(record)
    folder = Path(directory) if directory is not None else RECORDS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{record['record_id']}.json"
    text = json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False)
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != record:
            raise ValueError("An immutable record with this ID already exists")
    else:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return path


def saved_records(directory=None):
    folder = Path(directory) if directory is not None else RECORDS_DIR
    records, errors = [], []
    for p in sorted(folder.glob("*.json")):
        try:
            records.append(validate_record(json.loads(p.read_text(encoding="utf-8"))))
        except (ValueError, TypeError, KeyError, OSError) as exc:
            errors.append(f"{p.name}: {exc}")
    return sorted(records, key=lambda r: r["created_utc"], reverse=True), errors
