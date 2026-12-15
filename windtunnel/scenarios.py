#!/usr/bin/env python
"""
Registered scenario drafts — deterministic, direction-only counterfactuals.

A scenario is a REGISTERED what-if, never an observation. Drafts live in
windtunnel/data/scenarios/*.json and are indexed by scenario_registry.csv
(written by tools/register_scenario.py). This module holds the loader,
the validator and the deterministic rule of the first registered draft
(SCN-001: open-finance credit expansion × financial-management skills,
the cand_001 condition made operational).

Epistemic discipline (the four UI labels are the whole vocabulary):
  SOURCE-BACKED  — traceable to the verified corpus or a public source document
  SYNTHETIC      — owner-specified rule; direction only, never a magnitude
  ASSUMPTION     — unmeasured input; carries its sweep range, never an estimate
  NOT COMPUTED   — stated absence: effect sizes, probabilities, timelines, ROI

Guards enforced by validate_definition():
  - status stays "draft" until an M1 stakeholder review promotes it,
  - every "label" field starts with one of the four labels,
  - forbidden keys (roi / probability / forecast / impact_multiple / ...) never
    appear anywhere in the definition — a scenario draft cannot smuggle a
    forecast or a return figure through its schema,
  - no randomness: the direction rule is a pure function of its axes.

Run:  python -m scenarios            (self-check: validate SCN-001 + print the grid)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

HERE = Path(__file__).resolve().parent
SCENARIOS_DIR = HERE / "data" / "scenarios"
REGISTRY_CSV = HERE / "data" / "scenario_registry.csv"

LABELS = ("SOURCE-BACKED", "SYNTHETIC", "ASSUMPTION", "NOT COMPUTED")

REQUIRED_KEYS = (
    "scenario_id", "name", "status", "question", "origin", "policy_context",
    "condition", "axes", "rule", "outputs_what", "not_computed", "do_not_say",
    "labels_vocab", "promotion_path", "created_by", "created_utc",
)

# A draft definition may not carry these keys at any depth — the moment a
# probability or a return figure appears, the scenario stops being a draft and
# starts being a forecast (design doc §8 / do-not-say list).
FORBIDDEN_KEYS = (
    "roi", "return_on_investment", "probability", "probabilities", "p_value",
    "forecast", "forecasts", "projected", "expected_value", "impact_multiple",
    "confidence_interval", "best_case_as_base",
)


# ─── Load + validate ─────────────────────────────────────────────────────────

def validate_definition(d: dict[str, Any]) -> list[str]:
    """Return errors (empty = valid). Fail loudly, not silently."""
    errors: list[str] = []

    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k.lower() in FORBIDDEN_KEYS:
                    errors.append(f"{path}{k}: forbidden key — scenario drafts "
                                  "cannot carry forecasts/probabilities/ROI")
                if k == "label" and isinstance(v, str):
                    if not v.startswith(LABELS):
                        errors.append(f"{path}label '{v[:60]}' must start with one of {LABELS}")
                walk(v, f"{path}{k}.")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}].")

    walk(d)
    for key in REQUIRED_KEYS:
        if key not in d:
            errors.append(f"missing required key: {key}")
    status = d.get("status")
    if status not in ("draft", "reviewed"):
        errors.append(f"status is '{status}' — allowed here: 'draft' (registered, "
                      "awaiting M1) or 'reviewed' (M1 verdict on record)")
    if status == "reviewed":
        if "m1_review" not in d:
            errors.append("reviewed scenario must carry its m1_review block (verdict on record)")
        ref = str(d.get("rule", {}).get("theta", {}).get("registry_ref", ""))
        if not ref or ref.startswith("not yet"):
            errors.append("reviewed scenario: rule.theta.registry_ref must point at the "
                          "registered parameter (apply_scenario_m1 does this)")
    if d.get("labels_vocab") and list(d["labels_vocab"]) != list(LABELS):
        errors.append(f"labels_vocab must be exactly {list(LABELS)}")
    return errors


def definition_path(scenario_id: str) -> Path:
    matches = sorted(SCENARIOS_DIR.glob(f"{scenario_id}_*.json"))
    if not matches:
        raise FileNotFoundError(f"no definition for {scenario_id} in {SCENARIOS_DIR}")
    return matches[0]


def load_definition(scenario_id: str) -> dict[str, Any]:
    d = json.loads(definition_path(scenario_id).read_text(encoding="utf-8"))
    errors = validate_definition(d)
    if errors:
        raise ValueError(f"{scenario_id} invalid: {errors}")
    return d


def load_scenario_registry() -> pd.DataFrame:
    return pd.read_csv(REGISTRY_CSV) if REGISTRY_CSV.exists() else pd.DataFrame()


# ─── SCN-001 rule: the cand_001 condition, direction-only ────────────────────

def direction(financial_skill: float, theta: float) -> str:
    """Direction of the credit-access expansion contrast, SYNTHETIC.

    The corpus states the CONDITION (credit without financial-management
    capacity can worsen producers' situation), not a magnitude. Hence:
        helps  iff skill > theta,  harms  iff skill < theta,
    and the equality point is reported as the sign-flip boundary itself.
    """
    if abs(financial_skill - theta) < 1e-9:
        return "sign flip (boundary)"
    return "expansion helps" if financial_skill > theta else "expansion harms"


def direction_grid(skill_steps: int = 21, theta_low: float = 0.3,
                   theta_high: float = 0.9, theta_steps: int = 7) -> pd.DataFrame:
    """Tidy grid of directions over the (skill × theta) plane. Deterministic."""
    skills = [round(i / (skill_steps - 1), 2) for i in range(skill_steps)]
    thetas = [round(theta_low + (theta_high - theta_low) * i / (theta_steps - 1), 2)
              for i in range(theta_steps)]
    rows = [{"financial_skill": s, "theta": t, "direction": direction(s, t)}
            for t in thetas for s in skills]
    return pd.DataFrame(rows)


if __name__ == "__main__":
    reg = load_scenario_registry()
    print(f"scenario registry: {len(reg)} registered")
    for sid in (reg.scenario_id.tolist() if not reg.empty else []):
        d = load_definition(sid)
        print(f"  {sid}: '{d['name']}' status={d['status']} — definition valid")
    print(direction_grid(skill_steps=6, theta_steps=3).pivot(
        index="financial_skill", columns="theta", values="direction").to_string())
