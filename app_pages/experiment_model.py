"""A deterministic synthetic feedback experiment, not an estimated world engine.

State is group participation rate and perceived fairness (0–1). All response
parameters and group starting values are invented. No individual is modeled.
"""
from __future__ import annotations
import hashlib
import json
import math
from datetime import date
import pandas as pd

MODEL_VERSION = "mapping-listening-demo-1"
GROUPS = {"Perspective A": {"participation": .35, "fairness": .35},
          "Perspective B": {"participation": .50, "fairness": .60}}
DEFAULTS = {"access": .15, "delivery": .75, "communication": .10,
            "responsiveness": .30, "expectation_penalty": .20, "feedback": .10,
            "lag": 1, "quarters": 8, "variant": "Experience and expectations"}


def validate(parameters):
    if set(parameters) != set(DEFAULTS):
        raise ValueError("Experiment parameters do not match the supported model")
    for key in ["access", "delivery", "communication", "responsiveness", "expectation_penalty", "feedback"]:
        if key not in parameters or not math.isfinite(float(parameters[key])) or not 0 <= parameters[key] <= 1:
            raise ValueError(f"{key} must be finite and between 0 and 1")
    if parameters["variant"] not in ["Experience and expectations", "Experience only", "No opinion response"]:
        raise ValueError("Unknown mechanism variant")
    if type(parameters["quarters"]) is not int or not 1 <= parameters["quarters"] <= 12:
        raise ValueError("quarters must be an integer in 1..12")
    if type(parameters["lag"]) is not int or not 0 <= parameters["lag"] <= 4:
        raise ValueError("lag must be an integer in 0..4")


def simulate(parameters: dict) -> pd.DataFrame:
    validate(parameters)
    rows = []
    for group, start in GROUPS.items():
        for arm in ["Baseline", "Decision"]:
            p, opinion = start["participation"], start["fairness"]
            for quarter in range(parameters["quarters"] + 1):
                if quarter:
                    active = arm == "Decision" and quarter > parameters["lag"]
                    experience = parameters["access"] * parameters["delivery"] if active else 0.0
                    signal = parameters["communication"] if active else 0.0
                    previous_opinion = opinion
                    if parameters["variant"] != "No opinion response":
                        gap = max(0.0, signal - experience) if parameters["variant"] == "Experience and expectations" else 0.0
                        response = parameters["responsiveness"] * experience * (1 - opinion) - parameters["expectation_penalty"] * gap
                        opinion = min(1., max(0., opinion + response))
                    p = min(1., max(0., p + experience * (1 - p) + parameters["feedback"] * (previous_opinion - start["fairness"])))
                rows.append({"quarter": quarter, "perspective": group, "arm": arm,
                             "participation": p, "perceived_fairness": opinion,
                             "evidence_status": "synthetic_assumption"})
    return pd.DataFrame(rows)


def bundle(parameters, focus, context):
    simulate(parameters)  # validate the full configuration before serialization
    contents = {"model_version": MODEL_VERSION, "parameters": parameters, "focus": focus,
                "study_context": context, "group_initial_states": GROUPS,
                "provenance": "Synthetic deterministic group-level experiment; not fitted to listening or mapping",
                "time_unit": "quarter relative to scenario start; not dated forecasts"}
    payload = json.dumps(contents, sort_keys=True, default=str)
    contents["experiment_id"] = hashlib.sha256(payload.encode()).hexdigest()[:16]
    return contents


def load_bundle(text):
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("Experiment JSON must be an object")
    scope = value.get("study_context", {})
    required = {"zone", "issue", "period", "include_undated", "snapshot"}
    if not isinstance(scope, dict) or not required.issubset(scope) or not isinstance(scope["include_undated"], bool):
        raise ValueError("Saved study context is incomplete")
    if not all(isinstance(scope[k], str) for k in ["zone", "issue", "snapshot"]):
        raise ValueError("Saved study labels must be strings")
    period = scope["period"]
    if not isinstance(period, list) or len(period) != 2 or date.fromisoformat(period[0]) > date.fromisoformat(period[1]):
        raise ValueError("Saved study period is invalid")
    if value.get("model_version") != MODEL_VERSION or value.get("group_initial_states") != GROUPS:
        raise ValueError("Unsupported model version or initial states")
    if not isinstance(value.get("parameters"), dict):
        raise ValueError("Saved experiment parameters are missing")
    focus = value.get("focus")
    if focus is not None and (not isinstance(focus, dict) or
            not {"context", "entity_label", "record_id", "connection_basis"}.issubset(focus)):
        raise ValueError("Saved evidence focus is incomplete")
    rebuilt = bundle(value["parameters"], focus, value["study_context"])
    if rebuilt["experiment_id"] != value.get("experiment_id"):
        raise ValueError("Experiment contents do not match the saved ID")
    return value
