#!/usr/bin/env python
"""Runs inventory — every run on record across the platform.

Three kinds of run exist today: the wind-tunnel registry runs (engine, M2 —
not built yet), the hypergraph-NN training run, and the SHAP explanation run
that explains it. This page says what each one measured and what it does
*not* license.
"""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st

from app_pages.platform_status import (CHECKPOINTS, baseline_audit_summary,
                                       independent_training_run, nn_run, runs_inventory,
                                       shap_run, windtunnel_summary)

st.title(":material/playlist_play: All runs")
st.caption("Every run on record, with its scope and limits. Reconstruction scores are "
           "graph diagnostics; none measure employment outcomes, causal effects, or ROI.")

rows = runs_inventory()
if not rows:
    st.info("No runs on record. Create a wind-tunnel run with "
            "`python run_registry.py create --purpose '...' --n-sims 512`.")
else:
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True,
                 column_config={"quotable": "quotable outside?"})

# ─── Wind-tunnel engine runs ─────────────────────────────────────────────────
wt = windtunnel_summary()
st.markdown("### Wind-tunnel engine runs")
if not wt.get("ok"):
    st.warning(wt.get("reason", "registry missing"), icon=":material/warning:")
elif not wt["runs"]:
    st.info("No engine runs yet — M2 builds the world that produces them.")
else:
    cur_hash = wt["hash"]
    for r in wt["runs"]:
        rid = str(r["run_id"])
        with st.container(border=True):
            st.markdown(f"**`{rid}`** :blue-badge[{r.get('status', '—')}] — {r.get('purpose', '')}")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Simulations", f"{int(r.get('n_sims') or 0):,}")
            c2.metric("Registry frozen", f"v{r.get('registry_version')} · `{str(r.get('registry_hash'))[:12]}`")
            c3.metric("Created", str(r.get("created_utc", "—"))[:10])
            c4.metric("Verdicts", str(r.get("verdicts") or "not sealed"))
            if str(r.get("registry_hash")) != cur_hash:
                st.warning(f"Frozen hash ≠ current registry hash `{cur_hash}` — interpret any "
                           "future results against the frozen set, not the live one.",
                           icon=":material/warning:")
            else:
                st.caption(f"Frozen hash matches the current registry (`{cur_hash}`). "
                           "Results attach only to hash-matched runs.")

# ─── Hypergraph NN training run ──────────────────────────────────────────────
audit = baseline_audit_summary()
st.markdown("### Independent five-seed baseline audit")
if audit.get("ok"):
    a1, a2, a3 = st.columns(3)
    a1.metric("NN · type and degree matched",
              f"{audit['nn_matched_mean']:.3f} ± {audit['nn_matched_sd']:.3f}")
    a2.metric("Preferential attachment",
              f"{audit['pa_matched_mean']:.3f}", "same test pairs")
    a3.metric("Seeds NN beat baseline",
              f"{audit['nn_wins']} / {audit['seeds']}")
    st.warning(
        "The audit found no stable lift from the NN over degree-only topology on this "
        "documented graph snapshot. These ROC-AUC values describe ranking for masked "
        "record-membership reconstruction only; they are not measures of real ties, "
        "employment, impact, or funding value.",
        icon=":material/fact_check:",
    )
    st.markdown("**All audit comparisons**")
    audit_df = pd.read_csv(CHECKPOINTS.parent / "baseline_audit_results.csv")
    summary = (audit_df.groupby(["negative_set", "scorer"])["roc_auc"]
               .agg(mean="mean", sd="std", minimum="min", maximum="max")
               .reset_index())
    st.dataframe(summary, width="stretch", hide_index=True,
                 column_config={"mean": st.column_config.NumberColumn("mean AUC", format="%.3f"),
                                "sd": st.column_config.NumberColumn("SD", format="%.3f"),
                                "minimum": st.column_config.NumberColumn("min", format="%.3f"),
                                "maximum": st.column_config.NumberColumn("max", format="%.3f")})
    st.caption("Negative-sampling design and degree-match diagnostics: "
               "`hypergraph_nn/BASELINE_AUDIT.md`.")
else:
    st.info(audit.get("reason", "baseline audit unavailable"))

independent = independent_training_run()
st.markdown("### Latest independent training run")
if independent.get("ok"):
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Seed / selected epoch", f"{independent['seed']} / {independent['best_epoch']}")
        c2.metric("Validation AUC", f"{independent['validation_auc']:.3f}")
        c3.metric("Test AUC · NN", f"{independent['nn_test_auc']:.3f}")
        c4.metric("Test AUC · pref. attach.", f"{independent['pa_test_auc']:.3f}")
        st.caption(f"Run `{independent['run_id']}` · {independent['created_utc']} · "
                   f"split `{independent['split_sha256']}`. Context embeddings and model "
                   "checkpoint are saved inside its versioned folder. Existing production "
                   "checkpoint and dashboard candidates were left untouched.")
        run_dir = independent["path"]
        comparison_path = run_dir / "baseline_comparison.csv"
        if comparison_path.exists():
            st.dataframe(pd.read_csv(comparison_path), width="stretch", hide_index=True)
else:
    st.info(independent.get("reason", "no independent training run recorded"))

# ─── Historical hypergraph NN training run ───────────────────────────────────
nn = nn_run()
st.markdown("### Historical dashboard checkpoint (legacy protocol)")
if not nn.get("ok"):
    st.info(nn.get("reason", "no training history"))
else:
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Best val link AUC", f"{nn['best_val_link_auc']:.3f}",
                  f"epoch {nn['best_epoch']} of {nn['n_epochs']}")
        c2.metric("Last val link AUC", f"{nn['last_val_link_auc']:.3f}")
        c3.metric("Isolated actors", f"{nn['isolated_actors']}",
                  f"{nn['missing_links']} missing links")
        c4.metric("Degenerate pairs dropped", f"{nn['n_degenerate_dropped']}")
        st.caption(f"Single seed · best checkpoint `checkpoints/best.pt` ({nn['stamp']}). "
                   "`train`/`val` **link** in the history is the prediction *loss* (can exceed "
                   "1.0); the AUC is `link_auc_val` — this page reads the right field.")
    st.warning(
        "This single-seed checkpoint used the same link labels in its loss, epoch selection, "
        "and reported AUC. Keep it for historical dashboard visuals only; the independent "
        "audit above is the current reconstruction evaluation.",
        icon=":material/warning:")

# ─── NN training curves — the graphics behind the metrics ─────────────────────
_hist_p = CHECKPOINTS / "training_history.json"
if _hist_p.exists():
    try:
        _hist = json.loads(_hist_p.read_text(encoding="utf-8"))
        curve = pd.DataFrame([
            {"epoch": h["epoch"],
             "link loss (train)": h["train"].get("link"),
             "link loss (val)": h["val"].get("link"),
             "val link AUC": h["val"].get("link_auc_val")}
            for h in _hist
        ])
        _best = (curve.loc[curve["val link AUC"].idxmax()]
                 if curve["val link AUC"].notna().any() else None)
        st.markdown("**Training curves** — how the run got to the numbers above")
        c1, c2 = st.columns(2)
        with c1:
            _m = curve.melt(id_vars="epoch",
                            value_vars=["link loss (train)", "link loss (val)"],
                            var_name="series", value_name="loss")
            st.plotly_chart(
                px.line(_m, x="epoch", y="loss", color="series",
                        color_discrete_map={"link loss (train)": "#bb5a38",
                                            "link loss (val)": "#4a6d8c"},
                        template="plotly_white", height=280,
                        title="Link-prediction loss — train vs held-out")
                .update_layout(legend_title_text="", xaxis_title="epoch",
                               yaxis_title="loss"),
                width="stretch")
        with c2:
            _auc = (
                px.line(curve, x="epoch", y="val link AUC", template="plotly_white",
                        height=280, title="Legacy supervised-target AUC — per epoch")
                .add_hline(y=0.5, line_dash="dot", annotation_text="chance")
            )
            if _best is not None:
                _auc = _auc.add_vline(
                    x=int(_best["epoch"]), line_dash="dot", line_color="#bb5a38",
                    annotation_text=(f"best: epoch {int(_best['epoch'])} · "
                                     f"{_best['val link AUC']:.3f}"),
                    annotation_font_color="#bb5a38")
            st.plotly_chart(_auc.update_layout(showlegend=False, xaxis_title="epoch"),
                            width="stretch")
        st.caption(
            f"{len(curve)} epochs · single seed — historical convergence only; "
            f"the marker is the epoch of the "
            f"saved `best.pt` checkpoint."
        )
    except Exception as _e:
        st.caption(f"Training curves unavailable — {_e}")
else:
    st.info("No `training_history.json` on disk — the NN was never trained here.")

# ─── SHAP explanation run ────────────────────────────────────────────────────
sh = shap_run()
st.markdown("### SHAP explanation run")
if not sh.get("ok"):
    st.info(sh.get("reason", "no explanations on disk"))
else:
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Candidates explained", f"{sh['n_candidates']}",
                  f"{sh['n_links']} link scores · {sh['n_proxy_nodes']} proxy nodes")
        c2.metric("Seed", f"{sh['seed']}", "exact group-Shapley, no sampling")
        c3.metric("Checkpoint", f"`{sh['model_sha256']}`", "sha256-stamped")
        st.caption(f"Method: {sh['method']}. Group sizes: "
                   + ", ".join(f"{k}={v}" for k, v in sh["group_sizes"].items()))
        st.markdown("**Candidate flags**")
        flag_labels = {
            "low_semantic_evidence_structural_pattern_only":
                "structural-pattern-only (semantic < 15% of |attribution|)",
            "indistinguishable_to_model": "topology-only (total effect < 0.02)",
            "mixed": "mixed",
        }
        for flag, n in sh["flags"].items():
            st.markdown(f"- **{n}** — {flag_labels.get(flag, flag)}")
    if sh.get("proxy_verdict"):
        st.error(f"Proxy audit: {sh['proxy_verdict']}", icon=":material/gpp_maybe:")
    st.warning(
        "Single run — cross-seed stability not measured (ISSUES B16). These attributions "
        "explain the model, never the ecosystem. Do not quote externally.",
        icon=":material/warning:")

# ─── What none of these runs license ─────────────────────────────────────────
with st.container(border=True):
    st.markdown("**What none of these runs license**")
    st.markdown(
        "- No forecast, job count, ROI or impact multiple — by design (§8 guardrails).\n"
        "- No engine output: `run_0001` is registry plumbing (0 sims). Envelopes in the "
        "Decision tab are the design-doc example, banner-marked as such.\n"
        "- No quoted model performance until B2/B3 are closed (baseline → negatives → "
        "split holdout → multi-seed)."
    )
