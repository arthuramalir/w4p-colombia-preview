"""Persistent study controls rendered by the multipage entry point."""
from __future__ import annotations
import streamlit as st
import perception_analysis as pa
from app_pages.research_data import load_data


def context() -> dict:
    data = load_data()
    valid = data["events"].event_date.dropna()
    default_period = (valid.min().date(), valid.max().date())
    state = st.session_state
    state.setdefault("study_zone", "Necoclí")
    state.setdefault("study_issue", "All issues")
    state.setdefault("study_period", default_period)
    state.setdefault("study_undated", True)
    state.setdefault("study_entity", None)
    state.setdefault("study_record", None)
    state.setdefault("experiment_focus", None)
    period = state["study_period"]
    if len(period) != 2:
        period = (period[0], period[0]) if period else default_period
    return {"zone": state.study_zone, "issue": state.study_issue,
            "period": period, "include_undated": state.study_undated,
            "snapshot": data["snapshot"]}


def render_controls() -> dict:
    pending = st.session_state.pop("pending_study_context", None)
    if pending:
        for field, key in [("zone", "study_zone"), ("issue", "study_issue"),
                           ("period", "study_period"), ("include_undated", "study_undated")]:
            st.session_state[key] = pending[field]
    ctx = context()
    data = load_data()
    zones = sorted(set(z for zs in data["events"].zones for z in zs))
    st.markdown("**Study scope**")
    st.selectbox("Territory", ["All territories"] + zones, key="study_zone")
    st.date_input("Event period", key="study_period", format="YYYY-MM-DD")
    st.selectbox("Issue", ["All issues"] + list(pa.ISSUE_ORDER), key="study_issue",
                 format_func=lambda x: pa.ISSUE_LABELS.get(x, x))
    st.checkbox("Include undated records", key="study_undated")
    st.caption("Source event dates and reporting quarters. Data-entry dates are kept separate.")
    return context()


def scope_caption(*, experiment=False):
    ctx = context()
    lo, hi = ctx["period"]
    issue = pa.ISSUE_LABELS.get(ctx["issue"], ctx["issue"])
    st.caption(f"{ctx['zone']} · {lo} → {hi} · {issue} · "
               f"{'includes' if ctx['include_undated'] else 'excludes'} undated · "
               f"evidence snapshot {ctx['snapshot']}")
    if experiment:
        st.info("SYNTHETIC EXPERIMENT · response parameters and group states are invented. "
                "Observed mapping and listening provide context, not calibrated effects.")
