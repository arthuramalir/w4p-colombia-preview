#!/usr/bin/env python
"""Illustrative decision object — envelopes, hinges, measurement ideas and storylines."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from wt_loaders import load_decision

st.title("Decision object")
st.caption("An illustrative design-doc example: envelopes, assumed decision hinges, "
           "measurement ideas, storylines and early signals. It is not output from a "
           "running simulation or a financial valuation.")

d = load_decision()

if d is None:
    st.info("No decision output yet. Engine runs (M2/M3) will write one; "
            "an illustrative example lives in contracts/example_decision_output.json.")
else:
    if "EXAMPLE" in " ".join(d.get("warnings", [])):
        st.warning(
            "Showing EXAMPLE data (placeholder envelopes from the design doc) — "
            "not engine output.", icon=":material/warning:")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Example envelopes", "Assumed hinges", "Measurement options", "Storylines & signals"])

    with tab1:
        env = pd.DataFrame(d["envelopes"])
        env["error_plus"] = env.p90 - env.p50
        env["error_minus"] = env.p50 - env.p10
        verdict_colors = {"robust_improvement": "#2e7d32", "contingent": "#e65100",
                          "indistinguishable": "#78909c", "robust_no_change": "#78909c",
                          "robust_deterioration": "#c62828", "artifact": "#5e35b1"}
        with st.container(border=True):
            st.markdown("**Outcome across the surviving ensemble (p10–p90)**")
            fig = go.Figure()
            for _, r in env.iterrows():
                fig.add_trace(go.Scatter(
                    x=[r.objective_id], y=[r.p50], error_y=dict(
                        type="data", symmetric=False,
                        # plotly rejects a bare float here: needs array-like,
                        # and 0.61-0.44 is 0.16999999999999998, not 0.17.
                        array=[float(r.error_plus)], arrayminus=[float(r.error_minus)]),
                    mode="markers",
                    marker=dict(size=18,
                                color=verdict_colors.get(r.verdict, "#78909c")),
                    name=r.verdict, showlegend=False,
                    hovertext=(f"{r.objective_id}<br>{r.verdict}"
                               f"<br>p10={r.p10} p50={r.p50} p90={r.p90}"),
                    hoverinfo="text"))
            fig.update_layout(height=400, yaxis_title="outcome",
                              margin=dict(t=10, b=40))
            st.plotly_chart(fig, width="stretch")
        st.dataframe(env[["objective_id", "p10", "p50", "p90",
                          "baseline_delta_p50", "verdict"]].fillna(""),
                     width="stretch", hide_index=True)
        st.caption("Bar = p10–p90 across the surviving parameter envelope. "
                   "Color = verdict class (green robust, orange contingent, "
                   "grey indistinguishable).")

    with tab2:
        st.markdown("#### What the decision hinges on")
        for _, r in pd.DataFrame(d["decision_hinges"]).iterrows():
            with st.container(border=True):
                st.markdown(f"**`{r.parameter_id}`** :orange-badge[{r.status}]")
                st.caption(r.swing)
        st.caption("These are assumed/free parameters in an unvalidated skeleton. "
                   "The listed measurements may help investigate them; monetary VOI is not computed.")

    with tab3:
        st.info(
            "Illustrative measurement options and cost assumptions only. These are not "
            "quotes, EVPI/EVSI, or a calculated value-of-information ranking. The 25M COP "
            "sum does not establish a measurement budget or decision value."
        )
        for _, r in pd.DataFrame(d["value_of_information"]).iterrows():
            with st.container(border=True):
                st.metric(f"Illustrative test-cost assumption: {r.unknown}",
                          f"{r.test_cost_cop / 1e6:,.0f} M COP",
                          help=f"Possible measurement: {r.cheap_test}\nDecision question: {r.resolves}")

    with tab4:
        col1, col2 = st.columns([3, 2])
        with col1:
            sl = pd.DataFrame(d["storylines"])
            sl["freq"] = sl.frequency_in_ensemble.str.rstrip("%").astype(int)
            with st.container(border=True):
                st.markdown("**Storyline frequency across the ensemble**")
                fig = px.bar(sl, x="name", y="freq", color="freq",
                             color_continuous_scale=["#90a4ae", "#e65100", "#c62828"],
                             labels={"freq": "% of ensemble"})
                fig.update_layout(height=350, showlegend=False, margin=dict(t=10, b=10))
                st.plotly_chart(fig, width="stretch")
            for _, r in sl.iterrows():
                with st.container(border=True):
                    st.markdown(f"**{r.name}** ({r.frequency_in_ensemble})")
                    st.caption(r.causal_chain)
                    st.markdown(f":material/notification_important: *{r.early_signal}*")
        with col2:
            st.markdown("**Early warning (CLM)**")
            st.dataframe(pd.DataFrame(d["early_warning"]),
                         width="stretch", hide_index=True)
            st.caption("ROC-tested leading indicators: can the signal detect an "
                       "approaching tipping point before outcome metrics move? "
                       "Tested in-silico across hundreds of runs (M3/M4).")

    if d.get("warnings"):
        st.markdown("#### Warnings")
        for w in d["warnings"]:
            st.warning(w, icon=":material/warning:")
