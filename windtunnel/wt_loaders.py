#!/usr/bin/env python
"""Shared cached loaders for the wind-tunnel app pages.

Every loader is @st.cache_data so pages stay fast across reruns and
navigation switches. Read-only: this app never writes to the registry.

Two hardening rules this module now enforces:

1. **Fail-closed integrity.** ``ParameterRegistry.load()`` verifies the CSV
   content hash against its recorded meta hash. If verification fails
   (hand-edited CSV, interrupted save) the loaders return an ``integrity_ok
   = False`` status instead of loading silently with a stale hash. A caller
   must never be able to see "guards intact" off an unverifiable registry.

2. **Content-addressed cache keys.** Each cached loader is wrapped by a thin
   uncached function that folds ``fingerprint(path)`` into the cache key, so
   rebuilding a source CSV invalidates the entry on the next rerun instead of
   serving stale numbers until the process restarts. The public function
   names are unchanged; call sites are untouched.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from registry import GUARDS, GuardViolation, ParameterRegistry, RegistryIntegrityError
from run_registry import load_index

HERE = Path(__file__).resolve().parent
SKELETON_DIR = HERE / "data"
CONTRACTS = HERE / "contracts"
DECISION_LATEST = CONTRACTS / "example_decision_output.json"
ZONE_SUMMARY = HERE.parent / "analysis" / "zone_activity_summary.csv"

# file_fingerprint lives at the repo root; make sure it is importable whether
# this module is reached via the combined app (ROOT already on sys.path) or a
# standalone windtunnel run.
_ROOT = HERE.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from file_fingerprint import fingerprint  # noqa: E402

STATUS_COLORS = {"calibrated": "#2e7d32", "free": "#e65100", "assumed": "#5e35b1"}


# ─── Registry (fail-closed on integrity) ─────────────────────────────────────

@st.cache_data
def _load_registry(fp_csv: str, fp_meta: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    try:
        reg = ParameterRegistry.load()
    except RegistryIntegrityError as exc:
        # Fail-closed: an unverifiable registry must not load as healthy.
        return ([], {
            "version": None, "hash": None,
            "errors": [f"INTEGRITY: {exc}"],
            "guards_ok": False, "integrity_ok": False,
        })
    guards_ok = True
    try:
        reg.assert_guards()
    except GuardViolation:
        guards_ok = False
    return ([vars(p) for p in reg.parameters],
            {"version": reg.version, "hash": reg.hash(),
             "errors": reg.validate(), "guards_ok": guards_ok,
             "integrity_ok": True})


def load_registry() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    return _load_registry(
        fingerprint(SKELETON_DIR / "parameter_registry.csv"),
        fingerprint(SKELETON_DIR / "parameter_registry_meta.json"),
    )


def load_registry_status() -> dict[str, Any]:
    """Derived summary. Uncached on purpose: it is a cheap transform of the
    already-cached ``load_registry`` and must not outlive its cache entry."""
    params, meta = load_registry()
    pdf = pd.DataFrame(params) if params else pd.DataFrame()
    return {
        "version": meta["version"],
        "hash": meta["hash"],
        "n": len(params),
        "n_errors": len(meta["errors"]),
        "guards_ok": meta["guards_ok"],
        "integrity_ok": meta.get("integrity_ok", False),
        "n_calibrated": int((pdf.status == "calibrated").sum()) if not pdf.empty else 0,
        "n_free_swept": int(((pdf.status == "free") & pdf.sweep).sum()) if not pdf.empty else 0,
        "n_assumed": int((pdf.status == "assumed").sum()) if not pdf.empty else 0,
        "n_guards": len(GUARDS),
    }


# ─── Skeleton, warrant, runs, decision, asymmetry (content-keyed) ────────────

@st.cache_data
def _load_skeleton(*fps: str) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    for name in ("variables", "links", "loops", "mechanisms"):
        p = SKELETON_DIR / f"skeleton_{name}.csv"
        out[name] = pd.read_csv(p) if p.exists() else pd.DataFrame()
    return out


def load_skeleton() -> dict[str, pd.DataFrame]:
    return _load_skeleton(*[fingerprint(SKELETON_DIR / f"skeleton_{n}.csv")
                            for n in ("variables", "links", "loops", "mechanisms")])


@st.cache_data
def _load_warrant(fp: str) -> pd.DataFrame:
    p = SKELETON_DIR / "skeleton_warrant.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def load_warrant() -> pd.DataFrame:
    """Per-object evidence counts and pre-registered verdicts."""
    return _load_warrant(fingerprint(SKELETON_DIR / "skeleton_warrant.csv"))


@st.cache_data
def _load_runs(fp: str) -> list[dict[str, Any]]:
    return load_index()


def load_runs() -> list[dict[str, Any]]:
    return _load_runs(fingerprint(SKELETON_DIR / "run_registry.csv"))


@st.cache_data
def _load_decision(fp: str) -> dict[str, Any] | None:
    if not DECISION_LATEST.exists():
        return None
    return json.loads(DECISION_LATEST.read_text(encoding="utf-8"))


def load_decision() -> dict[str, Any] | None:
    return _load_decision(fingerprint(DECISION_LATEST))


@st.cache_data
def _load_zone_asymmetry(fp: str) -> pd.DataFrame:
    if not ZONE_SUMMARY.exists():
        return pd.DataFrame()
    return pd.read_csv(ZONE_SUMMARY)


def load_zone_asymmetry() -> pd.DataFrame:
    """The measured documentation asymmetry — the fact the observation model must reproduce."""
    return _load_zone_asymmetry(fingerprint(ZONE_SUMMARY))


def loop_polarity(row: Any, links_df: pd.DataFrame) -> str:
    """Computed from link signs — never trusted from the loop_id prefix."""
    ids = [s.strip() for s in str(row["links"]).split(",")]
    signs = links_df.set_index("link_id").loc[ids, "sign"]
    return "balancing" if (signs < 0).sum() % 2 else "reinforcing"
