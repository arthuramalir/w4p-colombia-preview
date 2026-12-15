"""Navigation and scope contracts for the impact portfolio."""
import runpy
import os
from pathlib import Path
import streamlit as st

S = st.session_state
PAGES = Path(__file__).resolve().parent
FINANCE = "Finance & Portfolio"
SECTIONS = {
    "Overview": ["Activity", "Territorial indicators", "Source records"],
    "Mapping": ["Geography", "Actors", "Initiatives", "Governance", "Co-creation", "Full network", "Structure", "Evolution"],
    "Listening": ["Accounts", "Sessions", "Themes", "Representation", "Documents"],
    "Sensemaking": ["Perspectives", "Semantic map", "Nested graph", "Evidence links", "Structure & Story", "Hypotheses"],
    FINANCE: ["Interventions", "Costs & flows", "Allocation", "Scenarios", "Bayesian views", "Sensitivity", "Evaluation"],
}
VIEWS = [*SECTIONS, "Worked examples"]
if os.getenv("W4P_PRESENTATION") != "1":
    VIEWS.append("Engine room")
SNAPSHOT = {
    "Initiatives": "Programme initiatives",
    "Governance": "Programme network", "Co-creation": "Co-creation network",
    "Full network": "All programme stages", "Structure": "Programme network",
    "Sessions": "Programme Listening sessions", "Themes": "Necoclí · 65 accounts",
    "Representation": "Necoclí · SISBEN and DANE reference populations",
    "Semantic map": "Programme documents", "Nested graph": "Semantic corpus",
    "Structure & Story": "Recorded network and document corpus",
    "Territorial indicators": "Necoclí · published indicators and optional uploads",
}
MODULES = {
    **{name:"ecosystem_brief" for name in ["Geography","Initiatives","Governance","Co-creation","Full network","Structure","Sessions"]},
    "Evolution":"mapping", "Accounts":"listening", "Themes":"perceptions",
    "Representation":"perceptions", "Semantic map":"thematic_map",
    "Evidence links":"structure_lab", "Structure & Story":"structure_story",
    "Interventions":"financial_layer", "Costs & flows":"financial_layer",
    "Allocation":"financial_layer", "Bayesian views":"bayesian_portfolio",
    "Sensitivity":"integrated_allocation",
}


def navigate(view, section=None):
    S.next_view = view
    if section:
        S.next_section = section


def section_menu(view):
    key = "section_"+view
    S.setdefault(key, SECTIONS[view][0])
    if "next_section" in S:
        target = S.pop("next_section")
        if target in SECTIONS[view]:
            S[key] = target
    return st.segmented_control(view+" views",SECTIONS[view],required=True,
        key=key,persist_state="session",label_visibility="collapsed")


def render_module(module, section):
    runpy.run_path(str(PAGES / (module+".py")),init_globals={
        "PUBLIC_VIEW":section, "EMBEDDED":True})


def public_analysis(section):
    if section in MODULES:
        render_module(MODULES[section], section)
    elif section == "Territorial indicators":
        from app_pages.territorial_monitoring import render_territorial_monitoring
        render_territorial_monitoring()
    elif section == "Nested graph":
        from app_pages.nested_semantic_ui import render_nested
        render_nested()
    elif section == "Scenarios":
        from app_pages.territory_workspace import portfolio_test
        portfolio_test()
    elif section == "Evaluation":
        choice = st.radio("Evaluation",["Employment outcomes","Recorded indicators","Decision review"],
                          horizontal=True,label_visibility="collapsed")
        if choice == "Recorded indicators":
            st.caption("Programme snapshot · Recorded evaluation measures across the export.")
            render_module("ecosystem_brief","Evaluation")
        elif choice == "Employment outcomes":
            render_module("employment_outcome",choice)
        else:
            render_module("allocation_flow",choice)
    else:
        raise ValueError(section)


def finance_context(section):
    if section in ("Interventions","Allocation","Costs & flows","Scenarios"):
        st.subheader("Employment support · Eight synthetic packages")
        st.write("Compare how many additional people enter paid work at 12 months under each package mix, relative to continuing current activity.")
        st.caption("Synthetic participants, costs and outcomes · Grant ceiling in millions of Colombian pesos (COP). The brief does not change the simulation.")
        if section == "Scenarios":
            st.caption("This stress test has its own budget and delivery assumptions.")
    elif section == "Bayesian views":
        st.caption("Separate model · Three alternative packages for one hypothetical group. These inputs do not change the eight-package ledger.")
    elif section == "Sensitivity":
        st.caption("Separate allocation model · Four funding options across three synthetic groups. Vary uncertainty to inspect allocation changes.")

