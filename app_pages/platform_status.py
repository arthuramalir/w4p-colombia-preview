#!/usr/bin/env python
"""Cached loaders shared by the platform-level pages (home, runs inventory).

Every figure here is computed from files on disk — nothing is generated.
Loaders are failure-tolerant: a missing artifact returns ``ok=False`` with a
reason instead of raising, so pages can *say what is missing* rather than
crash. Run through:  python app_pages/platform_status.py  (prints the numbers).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]           # .../work4progress_colombia (repo root)
W4P = ROOT                                           # this repo IS the project tree
WT = W4P / "windtunnel"
ANALYSIS = W4P / "analysis"
CHECKPOINTS = W4P / "hypergraph_nn" / "checkpoints"
INDEPENDENT_RUNS = CHECKPOINTS / "independent_runs"
BASELINE_AUDIT = W4P / "hypergraph_nn" / "baseline_audit_results.csv"

# Content fingerprints for cache keys: rebuilding any source CSV invalidates
# these loaders on the next rerun instead of serving stale figures until the
# process restarts (the engine-room page prints file hashes next to them).
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from file_fingerprint import fingerprint  # noqa: E402


def _read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except Exception:
        return None


def _stamp(path: Path) -> str:
    """File mtime as 'YYYY-MM-DD HH:MM' — traceable, not remembered."""
    if not path.exists():
        return "—"
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def _nrows(path: Path) -> int:
    """Data rows (not physical lines — text fields carry embedded newlines)."""
    if not path.exists():
        return 0
    first = pd.read_csv(path, nrows=0).columns[0]   # header read once, not per column
    return len(pd.read_csv(path, usecols=lambda c: c == first))


# ─── Evidence layer (work4progress claims) ───────────────────────────────────
@st.cache_data
def _claims_summary(*fps: str) -> dict[str, Any]:
    p = ANALYSIS / "embeddings" / "claims_index.csv"
    if not p.exists():
        return {"ok": False, "reason": "claims_index.csv missing — run the extraction pipeline"}
    ci = pd.read_csv(p)
    comm = ANALYSIS / "embeddings" / "views" / "community_assignments.csv"
    se = ANALYSIS / "semantic_evidence.csv"
    return {
        "ok": True,
        "n_claims": int(len(ci)),
        "n_pdfs": int(ci.source_pdf.nunique()) if "source_pdf" in ci else None,
        "n_records": int(ci.source_record_id.nunique()) if "source_record_id" in ci else None,
        "n_issues": int(ci.loc[ci.issue.ne("unmapped"), "issue"].nunique()) if "issue" in ci else None,
        "n_links": _nrows(se),
        "n_communities": int(pd.read_csv(comm)["community"].nunique()) if comm.exists() else None,
        "stamp": _stamp(p),
    }


def claims_summary() -> dict[str, Any]:
    return _claims_summary(
        fingerprint(ANALYSIS / "embeddings" / "claims_index.csv"),
        fingerprint(ANALYSIS / "embeddings" / "views" / "community_assignments.csv"),
        fingerprint(ANALYSIS / "semantic_evidence.csv"),
    )


# ─── Wind tunnel (registry, skeleton, engine runs) ───────────────────────────
@st.cache_data
def _windtunnel_summary(*fps: str) -> dict[str, Any]:
    reg_p = WT / "data" / "parameter_registry.csv"
    if not reg_p.exists():
        return {"ok": False, "reason": "parameter registry not seeded — run windtunnel/seed_registry.py"}
    reg = pd.read_csv(reg_p)
    meta = _read_json(WT / "data" / "parameter_registry_meta.json") or {}
    skel = {name: _nrows(WT / "data" / f"skeleton_{name}.csv")
            for name in ("variables", "links", "loops", "mechanisms")}
    warrant_p = WT / "data" / "skeleton_warrant.csv"
    verdicts: Counter = Counter()
    if warrant_p.exists():
        verdicts = Counter(pd.read_csv(warrant_p)["verdict"].fillna("—"))
    runs_p = WT / "data" / "run_registry.csv"
    runs = pd.read_csv(runs_p).to_dict("records") if runs_p.exists() else []
    return {
        "ok": True,
        "version": meta.get("version"),
        "hash": meta.get("hash", "—"),
        "n_params": int(len(reg)),
        "by_status": reg.status.value_counts().to_dict(),
        "n_free_swept": int(((reg.status == "free") & reg.sweep.astype(bool)).sum()) if "sweep" in reg else None,
        "skeleton": skel,
        "warrant": dict(verdicts),
        "runs": runs,
        "stamp": _stamp(reg_p),
    }


def windtunnel_summary() -> dict[str, Any]:
    files = [WT / "data" / "parameter_registry.csv",
             WT / "data" / "parameter_registry_meta.json",
             WT / "data" / "skeleton_warrant.csv",
             WT / "data" / "run_registry.csv"]
    files += [WT / "data" / f"skeleton_{n}.csv"
              for n in ("variables", "links", "loops", "mechanisms")]
    return _windtunnel_summary(*[fingerprint(p) for p in files])


# ─── Trust status: the plain-language health line for governance surfaces ────
def trust_status() -> dict[str, Any]:
    """The three checks a governance reader needs, in plain language.

    Shared by the sidebar, Home and the How-to-trust page so those surfaces
    can never disagree. Fail-closed by construction: a check that could not
    run reports failure — never a pass. Each item is ``{state, label,
    meaning}`` where state ∈ {ok, warn, error} and label never carries CLI
    text (the opt-in detail lives in meaning). Read-only, deliberately
    uncached: a stale "passing" would be worse than a slow read.
    """
    claims = claims_summary()
    wt = windtunnel_summary()

    # 1 · Evidence base — can we read the corpus at all?
    if claims.get("ok"):
        evidence = {
            "state": "ok",
            "label": (f"{claims['n_claims']:,} verified claims from "
                      f"{claims['n_pdfs']} source documents"),
            "meaning": "Every figure in this app traces back to those documents.",
        }
    else:
        evidence = {
            "state": "error",
            "label": "Evidence base could not be read",
            "meaning": claims.get("reason", "claims index missing"),
        }

    # 2 · Model guardrails — file integrity + the machine-checked rules.
    if not wt.get("ok"):
        guards = {
            "state": "warn",
            "label": "model registry not set up",
            "meaning": ("Nothing to check in this copy of the app. To set it "
                        f"up: {wt.get('reason', '')}"),
        }
    else:
        try:
            from wt_loaders import load_registry_status

            s = load_registry_status()
            if not s.get("integrity_ok", False):
                guards = {
                    "state": "error",
                    "label": "files do not match their recorded fingerprints",
                    "meaning": ("Something changed after results were "
                                "produced — those results are shown as "
                                "untrustworthy, not hidden."),
                }
            elif s.get("guards_ok"):
                guards = {
                    "state": "ok",
                    "label": "all guardrails passed",
                    "meaning": "The rules that keep results honest are holding.",
                }
            else:
                guards = {
                    "state": "error",
                    "label": "a safety rule was broken",
                    "meaning": ("Results relying on the broken rule are "
                                "marked misleading."),
                }
        except Exception:
            guards = {
                "state": "error",
                "label": "could not be verified",
                "meaning": ("The check itself failed — this app never "
                            "reports a pass it did not run."),
            }

    # 3 · Data-quality audit — the computed bias metrics with bounds.
    audit_p = ANALYSIS / "bias_audit.csv"
    try:
        if not audit_p.exists():
            audit = {
                "state": "warn",
                "label": "not computed yet",
                "meaning": "Run `python tools/bias_audit.py` to compute it.",
                "n_fail": 0, "n_hard": 0,
            }
        else:
            adf = pd.read_csv(audit_p)
            n_fail = int((adf["status"] == "FAIL").sum())
            n_hard = int(((adf["gate_type"] == "hard")
                          & (adf["status"] == "FAIL")).sum())
            if n_hard:
                audit = {
                    "state": "error",
                    "label": (f"{n_hard} blocking problem"
                              f"{'s' if n_hard != 1 else ''} — "
                              f"{n_fail} failing in total"),
                    "meaning": ("Affected data may not be used to rank "
                                "options until the problem is fixed."),
                    "n_fail": n_fail, "n_hard": n_hard,
                }
            elif n_fail:
                audit = {
                    "state": "warn",
                    "label": (f"{n_fail} issue{'s' if n_fail != 1 else ''} "
                              "to be aware of"),
                    "meaning": ("Known gaps that limit what can be claimed — "
                                "shown, not hidden."),
                    "n_fail": n_fail, "n_hard": 0,
                }
            else:
                audit = {
                    "state": "ok",
                    "label": "all checks passed",
                    "meaning": ("No data problem found that would block "
                                "use."),
                    "n_fail": 0, "n_hard": 0,
                }
    except Exception:
        audit = {
            "state": "error",
            "label": "could not be read",
            "meaning": "An unreadable audit is not a passing audit.",
            "n_fail": 0, "n_hard": 0,
        }

    return {"evidence": evidence, "guards": guards, "audit": audit,
            "claims": claims, "wt": wt}


# ─── The measured asymmetry the observation model must reproduce ─────────────
@st.cache_data
def _zone_asymmetry(fp: str) -> pd.DataFrame:
    p = ANALYSIS / "zone_activity_summary.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def zone_asymmetry() -> pd.DataFrame:
    return _zone_asymmetry(fingerprint(ANALYSIS / "zone_activity_summary.csv"))


# ─── Hypergraph NN: training run + SHAP explanation run ──────────────────────
@st.cache_data
def _nn_run(*fps: str) -> dict[str, Any]:
    hist_p = CHECKPOINTS / "training_history.json"
    hist = _read_json(hist_p)
    if hist is None:
        return {"ok": False, "reason": "training_history.json missing — the NN was never trained here"}
    # NOTE: train/val 'link' is the link-prediction LOSS (can exceed 1.0);
    # the AUC lives in 'link_auc_val'. Maximise that, never the loss.
    val = [(e["epoch"], e["val"].get("link_auc_val"))
           for e in hist if e.get("val", {}).get("link_auc_val") is not None]
    best_ep, best_auc = max(val, key=lambda t: t[1]) if val else (None, None)
    last_ep, last_auc = val[-1] if val else (None, None)
    diag = _read_json(CHECKPOINTS / "nn_diagnostics.json") or {}
    best_pt = CHECKPOINTS / "best.pt"
    return {
        "ok": True,
        "n_epochs": len(hist),
        "best_epoch": best_ep,
        "best_val_link_auc": round(best_auc, 3) if best_auc else None,
        "last_val_link_auc": round(last_auc, 3) if last_auc else None,
        "isolated_actors": len(diag.get("isolated_actors", [])),
        "missing_links": len(diag.get("missing_links", [])),
        "stage_gaps": len(diag.get("stage_gaps", [])),
        "n_degenerate_dropped": int(diag.get("n_degenerate_dropped", 0)),
        "coordination_concentration": diag.get("coordination_concentration"),
        "best_pt_sha": None,
        "stamp": _stamp(best_pt),
    }


def nn_run() -> dict[str, Any]:
    return _nn_run(
        fingerprint(CHECKPOINTS / "training_history.json"),
        fingerprint(CHECKPOINTS / "nn_diagnostics.json"),
        fingerprint(CHECKPOINTS / "best.pt"),
    )


@st.cache_data
def _shap_run(fp: str) -> dict[str, Any]:
    p = CHECKPOINTS / "shap_explanations.json"
    shap = _read_json(p)
    if shap is None:
        return {"ok": False, "reason": "shap_explanations.json missing — shap_analysis.py was never run"}
    md = shap.get("metadata", {})
    groups = md.get("groups", {})
    proxy = shap.get("proxy_audit", {}) or {}
    return {
        "ok": True,
        "method": md.get("method"),
        "seed": md.get("seed"),
        "stability": md.get("stability"),
        "model_sha256": (md.get("model_sha256") or "")[:12],
        "n_candidates": len(shap.get("candidate_summary", [])),
        "n_links": len(shap.get("link_explanations", [])),
        "n_proxy_nodes": len(proxy.get("nodes", [])) if isinstance(proxy.get("nodes"), list) else None,
        "group_sizes": {k: len(v) for k, v in groups.items()},
        "flags": dict(Counter(x.get("flag", "—") for x in shap.get("candidate_summary", []))),
        "proxy_verdict": proxy.get("verdict"),
        "proxy_record_context_share": proxy.get("mean_attribution_share"),
        "stamp": _stamp(p),
    }


def shap_run() -> dict[str, Any]:
    return _shap_run(fingerprint(CHECKPOINTS / "shap_explanations.json"))


@st.cache_data
def _baseline_audit_summary(fp: str) -> dict[str, Any]:
    """Independent five-seed reconstruction audit; never an impact estimate."""
    if not BASELINE_AUDIT.exists():
        return {"ok": False, "reason": "independent baseline audit not found"}
    df = pd.read_csv(BASELINE_AUDIT)
    if not {"seed", "negative_set", "scorer", "roc_auc"}.issubset(df.columns):
        return {"ok": False, "reason": "baseline audit columns are incomplete"}
    matched = df[df["negative_set"] == "same_type_degree_matched"]
    means = matched.groupby("scorer")["roc_auc"].mean()
    nn = matched[matched.scorer == "hypergraph_nn"].set_index("seed")["roc_auc"]
    pa = matched[matched.scorer == "preferential_attachment"].set_index("seed")["roc_auc"]
    common = nn.index.intersection(pa.index)
    return {
        "ok": True,
        "seeds": int(df["seed"].nunique()),
        "nn_matched_mean": float(means.get("hypergraph_nn", float("nan"))),
        "nn_matched_sd": float(matched.loc[matched.scorer == "hypergraph_nn", "roc_auc"].std()),
        "pa_matched_mean": float(means.get("preferential_attachment", float("nan"))),
        "nn_wins": int((nn.loc[common] > pa.loc[common]).sum()),
        "stamp": _stamp(BASELINE_AUDIT),
    }


def baseline_audit_summary() -> dict[str, Any]:
    return _baseline_audit_summary(fingerprint(BASELINE_AUDIT))


@st.cache_data
def _independent_training_run(*fps: str) -> dict[str, Any]:
    """Read the newest isolated, versioned single-seed training run, if present."""
    if not INDEPENDENT_RUNS.exists():
        return {"ok": False, "reason": "no versioned independent training runs yet"}
    folders = sorted(
        (p for p in INDEPENDENT_RUNS.iterdir() if p.is_dir() and (p / "manifest.json").exists()),
        key=lambda p: p.name,
        reverse=True,
    )
    if not folders:
        return {"ok": False, "reason": "no versioned independent training runs yet"}
    folder = folders[0]
    manifest = _read_json(folder / "manifest.json") or {}
    metrics = _read_json(folder / "metrics.json") or {}
    comparison = folder / "baseline_comparison.csv"
    matched = pd.read_csv(comparison) if comparison.exists() else pd.DataFrame()
    if not matched.empty and {"negative_set", "scorer", "roc_auc"}.issubset(matched.columns):
        matched = matched[matched.negative_set == "same_type_degree_matched"]
        means = matched.groupby("scorer")["roc_auc"].mean()
        nn_auc = means.get("hypergraph_nn")
        pa_auc = means.get("preferential_attachment")
    else:
        nn_auc = pa_auc = None
    return {
        "ok": True,
        "path": folder,
        "run_id": manifest.get("run_id", folder.name),
        "created_utc": manifest.get("created_utc", "—"),
        "seed": manifest.get("seed", "—"),
        "best_epoch": metrics.get("best_epoch", "—"),
        "validation_auc": metrics.get("validation_auc_degree_matched"),
        "split_sha256": metrics.get("split_sha256", "—"),
        "nn_test_auc": nn_auc,
        "pa_test_auc": pa_auc,
    }


def independent_training_run() -> dict[str, Any]:
    # Cache key = folder listing (a new run folder changes it) + the newest
    # run's file contents. Same manifest filter as the inner function.
    if not INDEPENDENT_RUNS.exists():
        return _independent_training_run("no-runs")
    names = tuple(sorted(p.name for p in INDEPENDENT_RUNS.iterdir()
                         if p.is_dir() and (p / "manifest.json").exists()))
    if not names:
        return _independent_training_run("no-runs")
    newest = INDEPENDENT_RUNS / names[-1]
    return _independent_training_run(
        *names,
        fingerprint(newest / "manifest.json"),
        fingerprint(newest / "metrics.json"),
        fingerprint(newest / "baseline_comparison.csv"),
    )


# ─── One inventory of every run on record ───────────────────────────────────
def runs_inventory() -> list[dict[str, Any]]:
    """Rows for the runs table: engine runs + model runs + explanation runs.

    Deliberately NOT cached: it aggregates the fingerprinted loaders above;
    caching it separately would let it outlive their invalidation.
    """
    rows: list[dict[str, Any]] = []

    wt = windtunnel_summary()
    for r in wt.get("runs", []):
        meta = _read_json(WT / "runs" / str(r["run_id"]) / "meta.json") or {}
        rows.append({
            "run": str(r["run_id"]),
            "kind": "wind tunnel engine",
            "when": _stamp(WT / "runs" / str(r["run_id"]) / "meta.json"),
            "scale": f"{int(r.get('n_sims') or 0)} sims · registry v{r.get('registry_version')}",
            "headline": str(r.get("purpose", "")),
            "status": str(r.get("status", "—")),
            "quotable": "no — registry plumbing only, no engine (M2)",
        })

    nn = nn_run()
    if nn.get("ok"):
        rows.append({
            "run": "hypergraph_nn training",
            "kind": "model fit",
            "when": nn["stamp"],
            "scale": f"{nn['n_epochs']} epochs · single seed",
            "headline": f"legacy link AUC {nn['best_val_link_auc']} (epoch {nn['best_epoch']}); "
                        f"{nn['isolated_actors']} isolated actors, {nn['missing_links']} missing links",
            "status": "complete",
            "quotable": "no — target labels reused in training; see independent baseline audit",
        })

    audit = baseline_audit_summary()
    if audit.get("ok"):
        rows.append({
            "run": "hypergraph_nn baseline audit",
            "kind": "multi-seed evaluation",
            "when": audit["stamp"],
            "scale": f"{audit['seeds']} seeds · matched + uniform negatives",
            "headline": (f"matched negatives: NN {audit['nn_matched_mean']:.3f} vs "
                         f"preferential attachment {audit['pa_matched_mean']:.3f}; "
                         f"NN higher in {audit['nn_wins']}/{audit['seeds']} seeds"),
            "status": "complete",
            "quotable": "reconstruction diagnostic only; no impact or causal meaning",
        })

    independent = independent_training_run()
    if independent.get("ok"):
        rows.append({
            "run": independent["run_id"],
            "kind": "independent model fit",
            "when": independent["created_utc"],
            "scale": f"seed {independent['seed']} · best epoch {independent['best_epoch']}",
            "headline": (f"test ROC-AUC {independent['nn_test_auc']:.3f} NN / "
                         f"{independent['pa_test_auc']:.3f} preferential attachment"
                         if independent.get("nn_test_auc") is not None
                         and independent.get("pa_test_auc") is not None
                         else "versioned membership-level train/validation/test run"),
            "status": "complete",
            "quotable": "reconstruction diagnostic only; no impact or causal meaning",
        })

    sh = shap_run()
    if sh.get("ok"):
        rows.append({
            "run": "SHAP explanations",
            "kind": "explanation",
            "when": sh["stamp"],
            "scale": f"{sh['n_candidates']} candidates · {sh['n_links']} links · "
                     f"{sh['n_proxy_nodes']} proxy nodes · seed {sh['seed']}",
            "headline": f"flags: " + ", ".join(f"{k.replace('low_semantic_evidence_','')}={v}"
                                               for k, v in sh["flags"].items())
                        + f" · proxy verdict: {sh['proxy_verdict']}",
            "status": "single run",
            "quotable": "no — cross-seed stability not measured (B16)",
        })
    return rows


if __name__ == "__main__":  # CLI check: run through the numbers without the UI
    import pprint
    print("claims    "); pprint.pp(claims_summary())
    print("windtunnel"); pprint.pp({k: v for k, v in windtunnel_summary().items() if k != "runs"})
    print("runs      "); pprint.pp(runs_inventory())
