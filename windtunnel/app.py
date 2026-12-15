#!/usr/bin/env python
"""
W4P Wind Tunnel — the single app.

Entry point. Navigation + shared sidebar. Pages live in app_pages/.

Run:  streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from wt_loaders import load_registry_status

st.set_page_config(
    page_title="W4P Wind Tunnel",
    page_icon=":material/tornado:",
    layout="wide",
)

# ─── Sidebar: status + navigation context ────────────────────────────────────

with st.sidebar:
    st.markdown(":material/tornado: **W4P Wind Tunnel**")
    st.caption("Schema-led synthetic database for uncertainty-aware\n"
               "impact-investing decisions. Design: SYNTHETIC_DB_THEORY_AND_DESIGN.md")

    try:
        s = load_registry_status()
        if not s.get("integrity_ok", False):
            st.error(
                "Registry integrity check FAILED — the CSV does not match its "
                "recorded hash. Treat every figure as unverified.",
                icon=":material/gpp_maybe:",
            )
        else:
            st.caption(f"Registry v{s['version']} · hash `{s['hash']}`")
            if s["n_errors"]:
                st.error(f"{s['n_errors']} validation errors", icon=":material/error:")
            else:
                st.success("Validation passed", icon=":material/check_circle:")
            if s["guards_ok"]:
                st.success(f"All {s['n_guards']} guards intact", icon=":material/shield:")
            else:
                st.error("Guard violation", icon=":material/gpp_maybe:")
    except FileNotFoundError:
        st.error("Registry not seeded — run `python seed_registry.py`",
                 icon=":material/error:")

    st.caption("This app is read-only.\nRegistries are written by CLI scripts.")

# ─── Navigation ──────────────────────────────────────────────────────────────

page = st.navigation(
    {
        "": [
            st.Page("app_pages/overview.py", title="Overview", icon=":material/home:"),
        ],
        "The wind tunnel": [
            st.Page("app_pages/decision.py", title="Decision", icon=":material/gavel:"),
            st.Page("app_pages/skeleton.py", title="Causal skeleton", icon=":material/account_tree:"),
            st.Page("app_pages/parameters.py", title="Parameter registry", icon=":material/tune:"),
            st.Page("app_pages/runs.py", title="Runs", icon=":material/playlist_play:"),
        ],
    },
    position="top",
)

page.run()
