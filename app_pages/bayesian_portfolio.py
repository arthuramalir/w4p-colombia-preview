"""Bounded research workbench: explicit assumptions, one view, alternative packages."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from financial_layer.bayesian import update_beliefs

ROOT = Path(__file__).resolve().parents[1]
st.header("How does an uncertain view change the comparison?")
if not globals().get("PUBLIC_VIEW"):
    st.page_link("app_pages/integrated_allocation.py", label="Open the integrated prior → view → portfolio allocation", icon=":material/account_balance_wallet:")
st.write("State a baseline, add an uncertain view, and inspect how the comparison changes.")
st.warning("Research demonstration. All numerical defaults below are invented assumptions, not fitted effects, "
           "verified costs or funding recommendations. Existing records support context and provenance; "
           "they do not calibrate this update. Grupo Social data are not used.")
st.caption("Black–Litterman-inspired Gaussian update · No market-equilibrium prior · One view per run")

with st.expander("How this fits the portfolio tool"):
    st.markdown("**Evidence and graph → uncertain beliefs → package response → feasible choices → review.**\n\n"
                "This workbench implements the belief update and an affordability comparison of mutually exclusive "
                "package alternatives. It does not yet model component interactions, shared capacity, participant "
                "overlap, delivery variability or a multi-package allocation. The graph does not supply effect sizes "
                "or covariance. Source reliability, statistical uncertainty and stakeholder preferences are distinct.")
    st.page_link("app_pages/ecosystem_brief.py", label="Inspect Mapping")
    st.page_link("app_pages/perceptions.py", label="Inspect Listening")
    st.page_link("app_pages/financial_layer.py", label="Open the separate synthetic multi-package engine")

st.subheader("1 · Baseline assumptions")
st.write("Three illustrative, mutually exclusive packages for the same hypothetical eligible population and "
         "12-month horizon. Effects are additional paid-work transition probability in percentage points versus "
         "continuing current activity. No cohort or causal effect has been estimated.")
labels = ["Training package", "Training + access package", "Market-linkage package"]
means, sds, costs = [], [], []
for i, col in enumerate(st.columns(3)):
    with col, st.container(border=True):
        st.markdown(f"**{labels[i]}**")
        means.append(st.number_input("Prior mean (pp)", -50.0, 50.0, [3., 5., 4.][i], .5, key=f"bp_mean_{i}"))
        sds.append(st.number_input("Prior uncertainty SD (pp)", .1, 30., 4., .5, key=f"bp_sd_{i}"))
        costs.append(st.number_input("Assumed grant cost (COP M)", 0., 1000., [15., 25., 20.][i], 1., key=f"bp_cost_{i}"))
st.caption("Prior uncertainties are independent in this first model. An SD describes uncertainty about a package's "
           "effect, not participant variation. Gaussian effects are unbounded approximations, not calibrated probabilities.")
prior_note = st.text_area("Baseline rationale and evidence still needed", key="bp_prior_note",
                          help="Record why these assumptions are being explored; notes do not calibrate parameters.")

st.subheader("2 · An explicit uncertain view")
enabled = st.checkbox("Apply a view", value=True, key="bp_enabled")
view_type = st.radio("View concerns", ["One package", "Difference between packages"], horizontal=True, key="bp_type")
target = st.selectbox("Package", range(3), format_func=lambda i: labels[i], index=1, key="bp_target")
p = np.zeros(3)
p[target] = 1.
reference = None
if view_type == "Difference between packages":
    reference = st.selectbox("Compared with", [i for i in range(3) if i != target],
                             format_func=lambda i: labels[i], key="bp_reference")
    p[reference] = -1.
q = st.number_input("View mean (pp; difference if relative)", -50., 50., 7., .5, key="bp_q")
view_sd = st.number_input("View uncertainty SD (pp)", .1, 100., 3., .5, key="bp_view_sd")
source = st.text_input("Source reference / graph record ID (optional)", key="bp_source")
rationale = st.text_area("Why this view, and what would challenge it?", key="bp_rationale")
st.caption("Source references are user-entered annotations, not verified graph links. A reported barrier does not "
           "estimate a numerical effect. This view is assumed independent of the prior evidence; do not reuse the "
           "same evidence in both. Each rerun starts from the prior, so edits do not repeatedly assimilate the view.")

mean = np.array(means)
cov = np.diag(np.square(sds))
post, post_cov = update_beliefs(mean, cov, p, q, view_sd) if enabled else (mean.copy(), cov.copy())
post_sd = np.sqrt(np.maximum(0., np.diag(post_cov)))
st.subheader("3 · What changed?")
comparison = pd.DataFrame({"Package": labels, "Prior mean (pp)": means, "Prior SD (pp)": sds,
                           "Updated mean (pp)": post, "Updated SD (pp)": post_sd,
                           "Mean change (pp)": post - mean})
st.dataframe(comparison.round(3), hide_index=True, width="stretch")
st.caption("Updated uncertainty concerns unknown parameters. It is not a predictive interval for delivered employment outcomes.")

st.subheader("4 · Compare affordable alternatives")
budget = st.number_input("Assumed grant ceiling (COP M)", 0., 1000., 25., 1., key="bp_budget")
table = comparison.copy()
table["Assumed grant cost (COP M)"] = costs
table["Affordable"] = np.array(costs) <= budget
table["Mean − 1.645 SD (pp)"] = post - 1.645 * post_sd
st.dataframe(table.round(3), hide_index=True, width="stretch")
st.caption("The lower bound is the approximate one-sided 95% posterior bound under these Gaussian assumptions. "
           "It is a sensitivity summary, not a default utility or a frequentist confidence interval. "
           "No package sums are computed: the alternatives overlap and cannot be added.")
eligible = [i for i in range(3) if costs[i] <= budget]
for name, values in [("Prior mean", mean), ("Updated mean", post), ("Updated lower bound", post - 1.645 * post_sd)]:
    best_value = max([0.] + [float(values[i]) for i in eligible])
    leaders = (["Continue current activity"] if abs(best_value) < 1e-9 else []) + [
        labels[i] for i in eligible if abs(values[i] - best_value) < 1e-9]
    st.write(f"**{name} comparison:** " + "; ".join(leaders))
st.caption("Continuation is zero incremental effect and zero additional grant by definition; existing activity and "
           "spending continue. These rankings depend entirely on the entered assumptions and do not establish a preferred real portfolio.")

st.subheader("5 · Review and export")
review = st.text_area("What observation or disagreement would trigger revision?", key="bp_review")
snapshot = {"model": "gaussian_single_view_v1", "evidence_status": "assumption_only", "unit": "percentage_points",
            "scope": "hypothetical_same_population_12_months_mutually_exclusive_packages",
            "packages": labels, "prior_mean": means, "prior_covariance": cov.tolist(),
            "prior_rationale": prior_note, "view": {"enabled": enabled, "P": p.tolist(), "q": q,
            "sd": view_sd, "source_annotation_unverified": source, "rationale": rationale},
            "posterior_mean": post.tolist(), "posterior_covariance": post_cov.tolist(),
            "assumed_costs_cop_m": costs, "assumed_budget_cop_m": budget, "review_trigger": review}
st.download_button("Download current assumptions and update", json.dumps(snapshot, indent=2, allow_nan=False),
                   "bayesian_portfolio_assumptions.json", "application/json")
st.caption("Download captures the current inputs and results. Nothing is written to source records or existing decision files.")
with st.expander("Current evidence availability"):
    rows = []
    for endpoint in ["protots", "evaluation-kpis", "perceptions", "session-listenings", "accelerated-enterprises"]:
        path = ROOT / "processed" / f"{endpoint}.csv"
        if path.exists():
            try:
                count = len(pd.read_csv(path, usecols=[0]))
            except pd.errors.EmptyDataError:
                count = 0
            rows.append({"Local table": endpoint, "Records": count})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.write("Record counts describe the local files, not unique participants or measured effects. Missing inputs "
             "include a verified cost ledger, comparable participant follow-up, defensible effect estimates and "
             "supported delivery dependencies. No numerical input above is fitted to these tables.")
