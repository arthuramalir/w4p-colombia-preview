"""Work4Progress Colombia impact portfolio and research workspaces."""
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
os.environ['ALC_COMBINED'] = '1'
sys.path.insert(0, str(ROOT / 'windtunnel'))
sys.path.insert(0, str(ROOT))
st.set_page_config(page_title='Work4Progress · Impact portfolio', page_icon=':material/landscape:', layout='wide', initial_sidebar_state='collapsed')

from app_pages.research_catalog import research_pages, engine

modules = research_pages()
main = st.Page("app_pages/portfolio_preview.py", title="Impact portfolio", icon=":material/landscape:", default=True)
lab = st.Page(engine, title="Engine room", icon=":material/handyman:", url_path="research")
page = st.navigation([main, lab, *modules], position="hidden")
if page.url_path != main.url_path:
    from app_pages.platform_status import trust_status
    from app_pages.study_context import render_controls

    st.page_link(main, label="Back to impact portfolio", icon=":material/arrow_back:")
    with st.sidebar:
        st.markdown(":material/tornado: **Work4Progress Colombia**")
        st.caption("Governance dashboard · Mapping, Listening, collective interpretation and decisions.")
        ts = trust_status()
        st.divider()
        st.markdown("**Dashboard status**")
        for name, item, icon in [("Evidence", ts["evidence"], ":material/description:"),
                                 ("Guardrails", ts["guards"], ":material/shield:")]:
            display = st.success if item["state"] == "ok" else st.warning if item["state"] == "warn" else st.error
            display(f"**{name}:** {item['label']}", icon=icon)
        if ts["audit"].get("n_hard", 0):
            st.warning(f"**Data audit:** {ts['audit'].get('n_fail', 0)} flagged checks; KPI validation limits measured-outcome claims.")
        else:
            st.caption("Data audit: " + ts["audit"]["label"])
        with st.popover("? What these checks mean"):
            st.caption("Quote grounding verifies text against a document, not the truth of each statement. Registry checks concern saved model rules.")
            st.write(ts["audit"]["meaning"])
            st.page_link("app_pages/bias_audit.py", label="Inspect the evidence audit")
        scoped_panel = (st.session_state.get("mapping_tabs") == "Time & activity" and page.title.startswith("Mapping")) or (
            st.session_state.get("listening_tabs") == "Recorded accounts & time" and page.title.startswith("Listening")) or (
            st.session_state.get("structure_views") == "Mapping–Listening links" and page.title == "Structure & Story") or page.url_path == "experiments"
        if page.url_path != "nlp-comparison":
            with st.expander("Study scope · territory, time & issue", expanded=scoped_panel):
                render_controls()
                st.caption("Applies to Time & activity, Recorded accounts & time, and Mapping–Listening links. "
                           "The original snapshot analyses and population reference frames keep their stated scope.")
        st.caption("Source records are read-only. Synthetic experiment setups and results can be downloaded.")
page.run()
