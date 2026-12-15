#!/usr/bin/env python
"""Bias audit — the computed bias metrics, with bounds and gates.

Companion to docs/BIAS_AUDIT_DESIGN.md. Reads analysis/bias_audit.csv, the
deterministic output of tools/bias_audit.py. Read-only: this page renders what
the audit computed; it never recomputes, adjusts, or reweights — and it is not
cached, so the figures are never staler than the file behind them.

House rules made visible on this page:
  • no composite bias score — every family stays separately visible (GOVERNANCE)
  • every value carries its uncertainty bound and bound kind (ci_kind)
  • benchmarks declare their provenance (owner_set vs external)
  • gate types: hard = blocks scoring, soft = constrains claims,
    placeholder = wired, activates when measured data replaces assumptions
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

AUDIT_CSV = ROOT / "analysis" / "bias_audit.csv"

_MARK = {"PASS": "\u2713", "WARN": "!", "FAIL": "\u2717"}


def _load() -> pd.DataFrame | None:
    if not AUDIT_CSV.exists():
        return None
    try:
        return pd.read_csv(AUDIT_CSV)
    except Exception:
        return None


st.title(":material/balance: Bias audit")
st.caption(
    "Bias here is computed, not declared: every metric below is produced by "
    "`tools/bias_audit.py` from files on disk, carries an uncertainty bound "
    "matched to its uncertainty type (Wilson sampling / Manski missing-data / "
    "Fr\u00e9chet identifiability / weighting sensitivity), and declares its "
    "benchmark's provenance. There is deliberately no single bias score — "
    "a composite would hide a hard failure behind a pass."
)

df = _load()
if df is None:
    st.info(
        "Audit not computed yet. Run: `python tools/bias_audit.py` "
        "(writes analysis/bias_audit.csv)."
    )
    st.stop()

n_fail = int((df["status"] == "FAIL").sum())
n_warn = int((df["status"] == "WARN").sum())
hard = df[(df["gate_type"] == "hard") & (df["status"] == "FAIL")]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Metrics", len(df), help="six families, computed; no composite index")
c2.metric("FAIL", n_fail, help="outside the declared threshold band")
c3.metric("WARN", n_warn, help="point estimate outside band, or CI straddles it")
c4.metric("Hard-gate failures", len(hard),
          help="a hard FAIL blocks the affected data from optimizer scoring")

if len(hard):
    st.error(
        f"{len(hard)} hard-gate failure(s): "
        + "; ".join(f"{r.metric_id} \u2014 {r.metric_name}" for r in hard.itertuples())
        + ". Until these clear, the affected data must not anchor reported figures.",
        icon=":material/gpp_maybe:",
    )

st.caption(
    "**Gate types** \u2014 `hard`: a FAIL blocks the data from optimizer scoring \u00b7 "
    "`soft`: a FAIL constrains claims (carried as an explicit constraint or an "
    "annotation on the output) \u00b7 `placeholder`: wired but not yet enforced; "
    "activates when measured data replaces the synthetic assumption."
)

for family, sub in df.groupby("family", sort=True):
    st.subheader(family.replace("_", " ").title())
    disp = sub.copy()
    disp["status"] = disp["status"].map(lambda s: f"{_MARK.get(s, ' ')} {s}")
    st.dataframe(
        disp[["metric_id", "metric_name", "value", "ci_lower", "ci_upper",
              "ci_kind", "benchmark", "benchmark_source", "status",
              "gate_type", "note"]],
        hide_index=True,
    )

with st.expander("What this audit deliberately does not compute"):
    st.markdown(
        "- **No composite bias score** \u2014 a single index would hide a hard "
        "failure behind a pass (GOVERNANCE: no composite score, ever).\n"
        "- **No fairness metrics on outcomes that don't exist** \u2014 parity "
        "ratios need person-level outcomes with ground truth; the source data "
        "has neither.\n"
        "- **No reweighting or correction** \u2014 the audit measures distortion "
        "for the decision layer to account for; it never silently fixes data "
        "(records are not agents).\n"
        "- **No probabilities about bias magnitudes** \u2014 bounds, not "
        "posteriors, until the world engine exists."
    )

st.caption(
    "Regenerate: `python tools/bias_audit.py` (add `--strict` to exit 1 on "
    "hard-gate failures) \u00b7 Formulas, thresholds and current values: "
    "`docs/BIAS_AUDIT_DESIGN.md` \u00b7 How these gates and bound widths feed "
    "value-of-information ranking: `docs/VOI_AND_UQ_DESIGN.md`"
)
