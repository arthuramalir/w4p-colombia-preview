#!/usr/bin/env python
"""Overview — where the project stands, what is known vs unknown, what M1 is."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from wt_loaders import STATUS_COLORS, load_registry, load_zone_asymmetry

st.title(":material/explore: How we handle uncertainty")
st.caption("**The wind tunnel**: a generative, schema-led synthetic world in which "
           "defendable causal theories are executed, stress-tested against measured "
           "reality, and used to answer *possibility*, *structure*, and "
           "*value-of-information* questions — never forecasts. "
           "Design doc: SYNTHETIC_DB_THEORY_AND_DESIGN.md §1.")

params, meta = load_registry()
if not params:
    st.error(
        "Registry did not load (integrity check failed or not seeded) — the "
        "figures on this page would be meaningless.",
        icon=":material/gpp_maybe:")
    st.stop()

# ─── Where we are ────────────────────────────────────────────────────────────

st.subheader("Where the project stands")
c1, c2, c3, c4 = st.columns(4, border=True)
c1.metric("M0 · registry", "done", "27 parameters as versioned rows")
c2.metric("M1 · skeleton review", "next", "stakeholder validation of the shape")
c3.metric("M2 · world engine", "not started", "minimal calibrated core (Necoclí)")
c4.metric("M3 · ensemble", "not started", "Morris → Sobol → PRIM")

st.markdown(
    "M0 delivered: every assumption in MODEL_ASSUMPTIONS.md resolves to a registry row; "
    "guards are machine-checked (K directionality, negative C entries, K estimation, "
    "records-as-agents); the causal skeleton v0 exists with loop polarity computed from "
    "link signs; runs freeze the registry hash they use; L1/L3 contracts are JSON-schema'd."
)

# ─── Known vs unknown ────────────────────────────────────────────────────────

st.subheader("What is known vs unknown")
st.caption("Rule of thumb (design doc §5): calibrated parameters describe how the program "
           "behaves; free parameters describe what nobody knows. The envelope across the "
           "free sweep is the deliverable.")

import pandas as pd  # noqa: E402

pdf = pd.DataFrame(params)
free_swept = pdf[(pdf.status == "free") & pdf.sweep]

col1, col2 = st.columns([1, 1])

with col1:
    with st.container(border=True):
        st.markdown("**Epistemic state of the model**")
        counts = pdf.status.value_counts().reset_index()
        counts.columns = ["status", "n"]
        fig = px.pie(counts, names="status", values="n", color="status",
                     color_discrete_map=STATUS_COLORS, hole=0.45)
        fig.update_layout(height=300, margin=dict(t=10, b=10),
                          legend=dict(orientation="h", y=-0.1))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"{len(free_swept)} free parameters are swept in the ensemble — "
                   "these are the dimensions of ignorance the wind tunnel maps.")

with col2:
    with st.container(border=True):
        st.markdown("**The bias the observation model must reproduce**")
        z = load_zone_asymmetry()
        if not z.empty:
            fig = px.bar(z, x="zone", y="source_records", text="source_records",
                         color="source_records",
                         color_continuous_scale=["#90a4ae", "#e65100"])
            fig.update_layout(height=300, showlegend=False, margin=dict(t=10, b=10),
                              coloraxis_showscale=False)
            st.plotly_chart(fig, width="stretch")
            st.caption("Documentation is not reality: Necoclí 243 records vs Bogotá 10 vs "
                       "Cartagena 3 (snapshot 2026-10-08). The simulated camera must take "
                       "photos this skewed, or the wind tunnel flatters the program.")
        else:
            st.info("zone_activity_summary.csv not found")

# ─── Honest summary ──────────────────────────────────────────────────────────

with st.container(border=True):
    st.markdown("**The honest summary**")
    st.markdown(
        f"- **Calibrated ({(pdf.status == 'calibrated').sum()}):** zone documentation shares, "
        "perception composition (52W/13M), K smoothing, listen→cocreate rate (weak: n=1).\n"
        f"- **Free ({(pdf.status == 'free').sum()}):** trust gains, thresholds, coupling α, "
        "backbone threshold — unknown by data scarcity, swept by design.\n"
        f"- **Assumed ({(pdf.status == 'assumed').sum()}):** structural choices incl. "
        "4 honesty guards — policies, not measurements.\n"
        "- **No engine yet:** decision envelopes shown in the Decision tab are the "
        "design-doc example, clearly banner-marked. M2 builds the world that fills them."
    )

# ─── What M1 is ──────────────────────────────────────────────────────────────

st.subheader("Next: M1 — validate the shape of causation")
st.markdown(
    "The skeleton in this app is a **v0 hypothesis** mined from the institution's own "
    "theory of change (108 causal claims + KPI chain). M1 stress-tests it:\n\n"
    "1. **Qualify every arrow** — sign, lag, mechanism, evidence type. Half the arrows "
    "will have empty slots; that is the shape of your ignorance, mapped.\n"
    "2. **Close the loops** — R1 (trust engine), R2 (success→trust), B1 (paperwork trap), "
    "R3 (documentation→funding). Ask the loop everyone *doesn't* talk about: is the "
    "reporting burden real?\n"
    "3. **Stakeholder review** — sit with network leads (Codespa, Interactuar, "
    "Conviventia, Uniban): *in the model, X dominates; does that match your experience?* "
    "Their yes/no reshapes the skeleton → v2.\n"
    "4. **Prune** — drop links the sensitivity analysis says don't matter (M3 will confirm; "
    "keep parsimony now).\n\n"
    "Deliverable: **skeleton v2 with stakeholder sign-off per loop** — the object M2's "
    "engine will actually run."
)
