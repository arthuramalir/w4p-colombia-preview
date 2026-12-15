#!/usr/bin/env python
"""Parameter registry — every parameter is a row with an epistemic status."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from registry import GUARDS
from wt_loaders import STATUS_COLORS, load_registry

st.title("Parameter registry")
st.caption("Every parameter is a row: its value, its epistemic status, and why. "
           "Free = unknown, swept. Calibrated = pinned to a measured fact. "
           "Assumed = structural choice.")

params, meta = load_registry()
if not params:
    st.error(
        "Registry did not load (integrity check failed or not seeded). "
        "Figures below would be meaningless — nothing is shown.",
        icon=":material/gpp_maybe:")
    st.stop()
pdf = pd.DataFrame(params)

c1, c2, c3, c4 = st.columns(4, border=True)
c1.metric("Parameters", len(pdf))
c2.metric("Calibrated", int((pdf.status == "calibrated").sum()))
c3.metric("Free & swept", int(((pdf.status == "free") & pdf.sweep).sum()))
c4.metric("Assumed", int((pdf.status == "assumed").sum()))

tab1, tab2, tab3 = st.tabs(["Status", "Sweep ranges", "Guards & rationale"])

with tab1:
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("**By status**")
            counts = pdf.status.value_counts().reset_index()
            counts.columns = ["status", "n"]
            fig = px.pie(counts, names="status", values="n", color="status",
                         color_discrete_map=STATUS_COLORS, hole=0.45)
            fig.update_layout(height=340, margin=dict(t=10, b=10))
            st.plotly_chart(fig, width="stretch")
    with col2:
        with st.container(border=True):
            st.markdown("**By group × status**")
            cross = pdf.groupby(["group", "status"]).size().reset_index(name="n")
            fig = px.bar(cross, x="group", y="n", color="status", barmode="stack",
                         color_discrete_map=STATUS_COLORS)
            fig.update_layout(height=340, margin=dict(t=10, b=10))
            st.plotly_chart(fig, width="stretch")

with tab2:
    free = pdf[(pdf.status == "free") & pdf.range_low.notna()].copy()
    if free.empty:
        st.info("No free parameters with ranges")
    else:
        with st.container(border=True):
            st.markdown("**Sweep ranges (grey) with current value (diamond)**")
            fig = go.Figure()
            for _, r in free.sort_values("parameter_id").iterrows():
                fig.add_trace(go.Scatter(
                    x=[r.range_low, r.range_high], y=[r.parameter_id, r.parameter_id],
                    mode="lines", line=dict(width=10, color="#90a4ae"),
                    showlegend=False, hoverinfo="text",
                    text=f"{r.parameter_id}: sweep [{r.range_low}, {r.range_high}]"))
                fig.add_trace(go.Scatter(
                    x=[r.value], y=[r.parameter_id], mode="markers", showlegend=False,
                    marker=dict(size=11, color="#e65100", symbol="diamond"),
                    hoverinfo="text", text=f"{r.parameter_id} current value: {r.value}"))
            fig.update_layout(
                height=max(360, 30 * len(free)),
                xaxis_title="swept range",
                margin=dict(t=10, b=40), yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, width="stretch")
        st.caption("Grey bar = sweep range in the designed ensemble (M3). "
                   "Diamond = registry's current value.")

with tab3:
    st.markdown("#### Guards — flip one and results become misleading by construction")
    values = dict(zip(pdf.parameter_id, pdf.value))
    gcols = st.columns(2)
    for i, (gid, expected) in enumerate(GUARDS.items()):
        actual = values.get(gid, "MISSING")
        ok = actual == expected
        with gcols[i % 2]:
            with st.container(border=True):
                icon = ":material/check_circle:" if ok else ":material/error:"
                (st.success if ok else st.error)(
                    f"{icon} `{gid}` = {actual!r}", icon=icon)

    st.markdown("#### Rationale — why each value is what it is")
    st.dataframe(
        pdf[["parameter_id", "status", "value", "assumption_ref", "rationale"]]
        .sort_values(["status", "parameter_id"]),
        width="stretch", hide_index=True)
