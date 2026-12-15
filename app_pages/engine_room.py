"""Engine room — the full technical appendix (the information dump).

Everything a builder, auditor or curious analyst needs, all in one place:
data spine with hashes, assumption registry and guards, run history, the
neural-net audit (including its negative result), decision contracts, build
lineage and the project's epistemic rules. Nothing on this page is a finding —
it is the machinery behind the findings.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from app_pages.platform_status import (
    BASELINE_AUDIT,
    CHECKPOINTS,
    INDEPENDENT_RUNS,
    WT,
    baseline_audit_summary,
    claims_summary,
    independent_training_run,
    nn_run,
    runs_inventory,
    shap_run,
    windtunnel_summary,
    zone_asymmetry,
)

ROOT = Path(__file__).resolve().parents[1]
WT_ROOT = ROOT / "windtunnel"

st.title(":material/handyman: Engine room — technical appendix")
st.caption(
    "The machinery behind every number in this app: data lineage, hashes, "
    "guards, run history and contracts. Nothing here is a finding or a "
    "recommendation; it is what makes the findings auditable."
)

# ─── 1 · Data spine ─────────────────────────────────────────────────────────
st.page_link("app_pages/nlp_comparison.py", label="NLP experiment · compare topics with perspectives", icon=":material/psychology:")
st.caption("English-facing comparison of saved cosine neighbours, working perspective mappings and the local Hyperbase test.")
st.subheader("1 · Data spine — key files, sizes, content hashes")
SPINE = [
    ("analysis/semantic_evidence.csv", "verified claims corpus (assertions × records)"),
    ("analysis/hypergraph_nodes.csv", "typed hypergraph nodes"),
    ("analysis/hypergraph_incidence.csv", "record→node incidence with roles"),
    ("analysis/embeddings/claims_index.csv", "claim index incl. controlled issue label"),
    ("windtunnel/data/parameter_registry.csv", "versioned assumption registry"),
    ("windtunnel/data/skeleton_links.csv", "causal skeleton links (live, v1)"),
    ("windtunnel/data/skeleton_candidates_links.csv", "reviewed candidate pool (52 accept / 8 reject — Julen Larrañaga, effective 2026-10-30; 4 relations promoted to v1, 1 held out)"),
    ("windtunnel/data/skeleton_candidates_decisions.csv", "durable adjudication ledger — re-applied on every rebuild"),
    ("windtunnel/data/scenario_registry.csv", "registered scenario drafts (what-if definitions, direction-only)"),
    ("windtunnel/data/run_registry.csv", "run lifecycle registry"),
    ("financial_layer/data/packages.csv", "synthetic cost packages"),
]


@st.cache_data(show_spinner=False)
def spine_table() -> pd.DataFrame:
    rows = []
    for rel, role in SPINE:
        p = ROOT / rel
        if p.exists():
            digest = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            rows.append({"file": rel, "role": role, "bytes": p.stat().st_size,
                         "sha256[:16]": digest})
        else:
            rows.append({"file": rel, "role": role, "bytes": None, "sha256[:16]": "MISSING"})
    return pd.DataFrame(rows)


st.dataframe(spine_table(), width="stretch", hide_index=True)
claims = claims_summary()
if claims.get("ok"):
    st.caption(
        f"Claims corpus: {claims['n_claims']:,} propositions / {claims['n_links']:,} "
        "provenance links (endpoint, record, attachment, PDF, page). "
        "`raw/` material may contain personal data and is excluded from this page."
    )

# ─── 2 · Registry & guards ──────────────────────────────────────────────────
st.subheader("2 · Assumption registry & machine-checked guards")
wt = windtunnel_summary()
if wt.get("ok"):
    cols = st.columns(4)
    cols[0].metric("Registry version", f"v{wt['version']}")
    cols[1].metric("Parameters", wt["n_params"],
                   help="every model assumption is a row: value, status, sweep range, rationale")
    s = wt["by_status"]
    cols[2].metric("Calibrated", s.get("calibrated", 0),
                   help="pinned by a measured source fact")
    cols[3].metric("Free / assumed", f"{s.get('free', 0)} / {s.get('assumed', 0)}",
                   help="free = nobody knows; assumed = owner/ research hypothesis")
    guards_ok = False  # fail-closed: only a successful verification can set this True
    guard_detail = {}
    integrity_ok = True
    try:
        from wt_loaders import load_registry_status
        status = load_registry_status()
        integrity_ok = status.get("integrity_ok", False)
        guards_ok = integrity_ok and status.get("guards_ok", False)
        guard_detail = status.get("guards", {})
    except Exception as exc:  # pragma: no cover - display only
        st.caption(f"Guard status unavailable: {exc}")
    if not integrity_ok:
        st.error("Registry integrity check FAILED — the CSV does not match its "
                 "recorded hash. Treat every figure as unverified.",
                 icon=":material/gpp_maybe:")
    elif guards_ok:
        st.success("All guards intact — flipped guards would mark results "
                   "misleading by construction (K-directionality, negative C "
                   "entries, estimating K, records-as-agents).",
                   icon=":material/shield:")
    else:
        st.error("Guard violation detected — see registry validation output.",
                 icon=":material/gpp_maybe:")
    if guard_detail:
        st.json(guard_detail)
else:
    st.warning(wt.get("reason", "registry not seeded"))

sk = wt.get("skeleton") if wt.get("ok") else None
if sk:
    st.caption(f"Live causal skeleton v1: {sk['variables']} variables · "
               f"{sk['links']} links · {sk['loops']} loops · {sk['mechanisms']} mechanisms. "
               "Links L1–L5 and mechanisms M_trust_presence/M_demonstration/M_fatigue are "
               "owner-authored (design doc §4); L6, L7 and M_key_person were promoted from the "
               "adjudicated candidate pool on 2026-10-28 (registry v2 — mapping CSV, promote log "
               "and decision ledger in `windtunnel/data/adjudication_logs/`). One link (L6) carries "
               "an owner-set sign: the corpus states the relation, not its direction (A-05).")

# ─── 3 · Run history ────────────────────────────────────────────────────────
st.subheader("3 · Run history (all registered runs)")
runs = runs_inventory()
if runs:
    st.dataframe(
        [{"run": r["run"], "kind": r["kind"], "when": r["when"],
          "headline": r["headline"], "status": r["status"],
          "quotable outside?": r["quotable"]} for r in runs],
        width="stretch", hide_index=True)
else:
    st.info("No runs on record. `run_registry.py create` registers a run; "
            "it does not execute simulations.")

# ─── 4 · Neural audit ───────────────────────────────────────────────────────
with st.expander("4 · Neural audit — the negative result, in full", expanded=False):
    audit = baseline_audit_summary()
    nn = nn_run()
    indep = independent_training_run()
    shap = shap_run()
    if audit.get("ok"):
        st.markdown(
            f"**Five-seed matched-negative audit**: NN ROC-AUC "
            f"{audit['nn_matched_mean']:.3f} ± {audit['nn_matched_sd']:.3f} vs "
            f"preferential attachment {audit['pa_matched_mean']:.3f}; NN wins "
            f"{audit['nn_wins']}/{audit['seeds']} seeds. Verdict: no stable lift "
            "over degree-only baselines. This is a masked record-membership "
            "reconstruction check on one graph snapshot — not evidence about "
            "jobs, programme effects, or ROI."
        )
    else:
        st.info(audit.get("reason", "baseline audit files not found"))
    if nn.get("ok"):
        st.caption(f"Legacy single-seed checkpoint: {nn.get('n_epochs')} epochs, "
                   f"best epoch {nn.get('best_epoch')} "
                   f"(val link AUC {nn.get('best_val_link_auc')}) — a training "
                   "diagnostic, not an independent estimate.")
    if indep.get("ok"):
        st.caption(f"Latest isolated retraining: `{indep['run_id']}` · seed "
                   f"{indep['seed']} · epoch {indep['best_epoch']} · split hash "
                   f"`{str(indep['split_sha256'])[:12]}` — did not replace the "
                   "legacy checkpoint.")
    if shap.get("ok"):
        st.caption(f"SHAP explanation run · model `{shap.get('model_sha256', 'n/a')}` — "
                   f"{shap.get('proxy_verdict', '')} ({shap.get('stability', '')})")
    audit_files = sorted(p.name for p in Path(BASELINE_AUDIT).glob("*")) \
        if Path(BASELINE_AUDIT).exists() else []
    indep_files = sorted(p.name for p in Path(INDEPENDENT_RUNS).glob("*")) \
        if Path(INDEPENDENT_RUNS).exists() else []
    st.caption(f"Artifact dirs: `hypergraph_nn/BASELINE_AUDIT/` ({len(audit_files)} files) · "
               f"`hypergraph_nn/checkpoints/independent_runs/` ({len(indep_files)} runs) · "
               f"checkpoints in `{CHECKPOINTS.name}`.")

# ─── 5 · Decision contracts ─────────────────────────────────────────────────
with st.expander("5 · Decision contracts (L1 input / L3 output examples)", expanded=False):
    st.markdown(
        "Every future decision object must validate against these JSON Schemas. "
        "The examples below are illustrative — synthetic, not a real allocation."
    )
    for name in ("example_decision_input.json", "example_decision_output.json"):
        p = WT_ROOT / "contracts" / name
        st.markdown(f"**`{name}`**")
        if p.exists():
            st.json(json.loads(p.read_text(encoding="utf-8")))
        else:
            st.warning(f"{p} not found")
    for name in ("decision_input.schema.json", "decision_output.schema.json"):
        st.caption(f"Schema: `windtunnel/contracts/{name}`")

# ─── 6 · Build lineage ──────────────────────────────────────────────────────
with st.expander("6 · Build lineage — what builds what", expanded=False):
    st.markdown(
        "| Builder | Reads | Writes |\n|---|---|---|\n"
        "| `merge_claims.py` | `analysis/llm_extraction/out/*.jsonl`, `pdf_text/` | `analysis/semantic_evidence.csv` |\n"
        "| `build_hypergraph.py` | `raw/` API snapshots | `analysis/hypergraph_*.csv` |\n"
        "| `build_embeddings.py` | `semantic_evidence.csv` | `analysis/embeddings/` (issue labels, vectors) |\n"
        "| `build_views.py` | embeddings | scatter / communities / alluvial views |\n"
        "| `clean_kpis.py` | raw KPI records | `analysis/synthetic_kpis.csv` |\n"
        "| `build_skeleton_candidates.py` | `semantic_evidence.csv`, `claim_link_map.csv`, `skeleton_warrant.csv` | `windtunnel/data/skeleton_candidates_links.csv` |\n"
        "| `tools/review_candidates.py` | staging + warrant | reviewer CSV export (download-only) |\n"
        "| `tools/merge_candidates_adjudication.py` | reviewer CSVs | decision ledger + staging stamps + merge log |\n"
        "| `tools/apply_variable_mapping.py` | mapping CSV | registry bump (v2) + pool statuses + promote log |\n"
        "| `tools/register_scenario.py` | scenario definition JSON | `scenario_registry.csv` + registration log |\n"
        "| `windtunnel/seed_registry.py` | `MODEL_ASSUMPTIONS.md` §3 + measured files | `parameter_registry.csv`, skeleton tables |\n"
        "| `export_gephi.py`, `export_zone_views.py`, `export_ecosystem_views.py` | hypergraph | Gephi/graphml exports |\n"
        "| app pages | everything above (read-only) | nothing — the app never writes |"
    )

# ─── 7 · Epistemic rules ────────────────────────────────────────────────────
with st.expander("7 · Epistemic rules this app enforces", expanded=False):
    st.markdown(
        "- **Provenance everywhere.** Observed claims trace to (endpoint, "
        "record_id, attachment_id, PDF, page). Synthetic inputs carry their own "
        "labels and never pose as observations.\n"
        "- **The epistemic cut.** Observed, inferred and assumed live in "
        "separate namespaces; scenarios never enter observed exports.\n"
        "- **The do-not-say list.** No 'in Colombia, X causes Y'; no synthetic "
        "result as evidence about a real zone; no best-case-as-base-case; no "
        "ROI-per-zone or impact multiples — the moment a number appears it gets "
        "laundered into a KPI (`SYNTHETIC_DB_THEORY_AND_DESIGN.md` §8).\n"
        "- **Guarded registry.** Calibrated parameters must cite a source; free "
        "parameters must carry sweep ranges; results attach only to hash-matched "
        "frozen runs; sealing requires pre-registered verdict counts.\n"
        "- **Zone asymmetry, stated.** Documentation volume per zone — "
        + " / ".join(
            f"{int(r.source_records)} {r.zone}"
            for r in zone_asymmetry().itertuples())
        + " — every territorial view carries this caveat."
    )
