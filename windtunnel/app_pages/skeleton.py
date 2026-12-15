#!/usr/bin/env python
"""Causal skeleton v1 — variables, signed links, loops (polarity computed), mechanisms."""

from __future__ import annotations

import streamlit as st

from wt_loaders import load_skeleton, load_warrant, loop_polarity

st.title(":material/account_tree: Assumptions & causal links")
st.caption("The causal skeleton (v1) — the hypothesized shape of causation "
           "(design doc §4) — plus the first adjudicated promotions: "
           "links L6/L7 and mechanism M_key_person entered from the reviewed candidate pool on "
           "2026-10-28 via `tools/apply_variable_mapping.py` (registry v2, mapping + promote log in "
           "`adjudication_logs/`). Loop polarity is COMPUTED from link signs, not asserted. "
           "M1 = stakeholder review of this shape.")

skeleton = load_skeleton()
links = skeleton["links"]
loops = skeleton["loops"].copy()
warrant = load_warrant()
verdict = dict(zip(warrant.object_id, warrant.verdict)) if not warrant.empty else {}

tab1, tab2, tab3 = st.tabs(["Loops", "Links & variables", "Mechanisms (CMO)"])

with tab1:
    loops["computed_polarity"] = loops.apply(
        lambda r: loop_polarity(r, links), axis=1)
    for _, r in loops.iterrows():
        reinforcing = r.computed_polarity == "reinforcing"
        icon = ":material/circle:" if reinforcing else ":material/circle_half:"
        with st.container(border=True):
            badge = (":red-badge[reinforcing]" if reinforcing
                     else ":blue-badge[balancing]")
            st.markdown(f"{icon} **{r.loop_id}** — {badge} · "
                        f"control parameter: `{r.control_parameter}`")
            st.caption(r.character)
    st.caption("🔴 reinforcing = growth engine or vicious cycle · "
               "🔵 balancing = stabilizer or trap. Sweep the control parameter "
               "to map the tipping boundary.")

with tab2:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Signed links**")
        lf = links.copy()
        lf["sign"] = lf["sign"].map({1: "+1", -1: "−1"})
        lf["review"] = lf.link_id.map(verdict).fillna("—")
        lf["a05_sign_flag"] = lf.evidence_basis.str.contains("OWNER-SET", na=False) \
            .map({True: "⚠ owner-set", False: ""})
        st.dataframe(lf, width="stretch", hide_index=True)
        flagged = lf.loc[lf.a05_sign_flag != "", "link_id"].tolist()
        if flagged:
            st.warning(
                f"A-05: {', '.join(flagged)} carry an owner-set sign — the corpus states the "
                "relation but not its direction (the one stated sign points at a different "
                "endpoint). Treat these signs as hypotheses with sweep ranges, never as corpus "
                "findings; the review column shows the documentary verdict of each link.",
                icon=":material/warning:")
    with col2:
        st.markdown("**Variables**")
        st.dataframe(skeleton["variables"], width="stretch", hide_index=True)
        st.caption("`v_care_burden` and `v_gender_constraints` are claims-only (unmeasured) — "
                   "their `measured_in_reality` says so on the row; no KPI observes them yet.")

with tab3:
    mf = skeleton["mechanisms"].copy()
    mf["review"] = mf.mechanism_id.map(verdict).fillna("—")
    st.dataframe(mf, width="stretch", hide_index=True)
    st.caption("Each mechanism row is a demi-regularity: in context C, mechanism M "
               "tends to produce outcome O (realist evaluation). The same rows are the "
               "CMO-mining recovery targets — agreement/disagreement tells us whether the "
               "mining method works, because the truth is in the table. "
               "`M_key_person` (single-promoter dependency, rides on v_org_capacity) entered by "
               "adjudication 2026-10-28: one supporting claim → partial, like M_trust_presence.")
