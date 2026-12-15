"""Original research routes and their common index."""
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]


def research_pages():
    WT = "windtunnel/app_pages"
    modules = [
        st.Page("app_pages/home.py", title="Home", icon=":material/home:", url_path="home", visibility="hidden"),
        st.Page("app_pages/ecosystem_brief.py", title="Mapping · Ecosystem overview", icon=":material/travel_explore:", url_path="ecosystem-brief", visibility="hidden"),
        st.Page("app_pages/perceptions.py", title="Listening · Perceptions", icon=":material/record_voice_over:", url_path="perceptions", visibility="hidden"),
        st.Page("app_pages/structure_story.py", title="Structure & Story", icon=":material/account_tree:", url_path="structure-story", visibility="hidden"),
        st.Page("app_pages/thematic_map.py", title="Document themes", icon=":material/map:", url_path="thematic-map", visibility="hidden"),
        st.Page("app_pages/investment_example.py", title="Example · Governance cycle", icon=":material/lightbulb:", url_path="investment-example", visibility="hidden"),
        st.Page("app_pages/necocli_tourism.py", title="Example · Necoclí tourism", icon=":material/travel_explore:", url_path="necocli-tourism", visibility="hidden"),
        st.Page("app_pages/integrated_allocation.py", title="Bayesian allocation · Portfolio simulation", icon=":material/account_balance_wallet:", url_path="bayesian-allocation", visibility="hidden"),
        st.Page("app_pages/bayesian_portfolio.py", title="Bayesian portfolio · Research workbench", icon=":material/model_training:", url_path="bayesian-portfolio", visibility="hidden"),
        st.Page("app_pages/employment_outcome.py", title="1 · Outcome: paid work at 12 months", icon=":material/monitoring:", url_path="employment-outcome", visibility="hidden"),
        st.Page("app_pages/allocation_flow.py", title="2 · Draft allocation (rehearsal)", icon=":material/gavel:", url_path="allocation-flow", visibility="hidden"),
        st.Page("app_pages/financial_layer.py", title="3 · Costs & packages", icon=":material/account_balance:", url_path="financial-layer", visibility="hidden"),
        st.Page("app_pages/scenarios.py", title="4 · What if the rules change?", icon=":material/change_circle:", url_path="scenarios", visibility="hidden"),
        st.Page(f"{WT}/skeleton.py", title="5 · Assumptions & causal links", icon=":material/account_tree:", url_path="wt-skeleton", visibility="hidden"),
        st.Page(f"{WT}/overview.py", title="6 · How we handle uncertainty", icon=":material/explore:", url_path="wt-overview", visibility="hidden"),
        st.Page("app_pages/bias_audit.py", title="7 · Bias gate (audit)", icon=":material/balance:", url_path="bias-audit", visibility="hidden"),
        st.Page("app_pages/experiments.py", title="8 · Opinion & participation experiment", icon=":material/science:", url_path="experiments", visibility="hidden"),
        st.Page("app_pages/engine_room.py", title="Technical appendix", icon=":material/handyman:", url_path="engine-room", visibility="hidden"),
        st.Page("app_pages/nlp_comparison.py", title="NLP · topics to perspectives", icon=":material/psychology:", url_path="nlp-comparison", visibility="hidden"),
        st.Page("app_pages/platform_runs.py", title="All runs", icon=":material/playlist_play:", url_path="runs-inventory", visibility="hidden"),
        st.Page(f"{WT}/parameters.py", title="Parameter registry", icon=":material/tune:", url_path="wt-parameters", visibility="hidden"),
        st.Page(f"{WT}/runs.py", title="Wind-tunnel runs", icon=":material/science:", url_path="wt-runs", visibility="hidden"),
        st.Page(f"{WT}/decision.py", title="Decision object", icon=":material/description:", url_path="wt-decision", visibility="hidden"),
        st.Page(f"{WT}/trace.py", title="Evidence trace", icon=":material/fact_check:", url_path="evidence-trace", visibility="hidden"),
        st.Page("app.py", title="Full evidence", icon=":material/query_stats:", url_path="evidence", visibility="hidden"),
        st.Page("app_pages/network_visualization.py", title="Network workbench", icon=":material/hub:", url_path="network-visualization", visibility="hidden"),
        st.Page("app_pages/possible_additional_data.py", title="Possible additional data", icon=":material/add_circle:", url_path="possible-additional-data", visibility="hidden"),
        st.Page("app_pages/how_to_trust.py", title="Governance charter", icon=":material/fact_check:", url_path="how-to-trust", visibility="hidden"),
    ]
    return modules


def engine():
    modules = research_pages()
    st.caption("WORK4PROGRESS   /   RESEARCH")
    st.title("Engine room")
    st.write("Inspect the original workspaces, supporting calculations and unfinished research. Each original page uses its own controls.")
    catalog, gaps = st.tabs(["All modules", "Open questions & missing inputs"])
    with catalog:
        groups = {
            "Evidence & interpretation": ["ecosystem-brief","perceptions","structure-story","thematic-map","evidence","nlp-comparison","network-visualization","evidence-trace"],
            "Cases & portfolio methods": ["home","investment-example","necocli-tourism","employment-outcome","allocation-flow","financial-layer","bayesian-allocation","bayesian-portfolio"],
            "Experiments & uncertainty": ["scenarios","experiments","wt-skeleton","wt-overview","wt-parameters","wt-runs","wt-decision"],
        }
        used = {slug for items in groups.values() for slug in items}
        groups["Audits & provenance"] = [item.url_path for item in modules if item.url_path not in used]
        for i, (label, slugs) in enumerate(groups.items()):
            if i % 2 == 0:
                cols = st.columns(2)
            with cols[i % 2], st.container(border=True, height="stretch"):
                st.subheader(label)
                for item in modules:
                    if item.url_path in slugs:
                        st.page_link(item, label=item.title.split(" · ", 1)[-1] if item.title[0].isdigit() else item.title)
    with gaps:
        st.caption("Research agenda · A local draft or demonstration does not establish approval or measured impact.")
        for name, detail in [
            ("Employment and additionality", "Link eligibility at entry to individual 12-month follow-up. Resolve missing outcomes, job quality, subgroup definitions and the comparison condition."),
            ("Care and service costs", "Check demand with non-attendees, confirm provider capacity and obtain quotes for training, care and evaluation. Reconcile grants, capital, in-kind resources and participant time."),
            ("Tourism and territory", "Verify plan links, current prices, route permissions, repeat demand and who is paid. Territorial monitoring accepts a structured upload. Check indicator definitions and denominators."),
            ("Listening and language", "Review generated English meanings and remaining topic-only claims. Test competing interpretations with participants and document absent perspectives."),
            ("Numerical views", "Document independent evidence for effects and uncertainty. Joint and correlated views exist in Python. The demo edits one view. Review dependencies before combining sources."),
            ("Portfolio relationships", "Check shared participants, capacity and interactions. Compare robust decisions separately from expected-outcome rankings. Formal information value is still a research question."),
            ("Networks and simulation", "Shared records establish co-membership only. The neural audit found no stable improvement. The behavioural experiment is separate from the unfinished agent-based engine."),
            ("Governance and reproducibility", "Confirm review owners, decision authority and change history. Case drafts, calculation snapshots and synthetic reviews have separate scopes.")
        ]:
            st.markdown("**"+name+"**")
            st.write(detail)
        with st.expander("Method notes and research specifications"):
            for stem in ["BLACK_LITTERMAN_FORMULATION","INTEGRATED_BAYESIAN_ALLOCATION","SEMANTIC_ARCHITECTURE","CARE_SEMANTIC_MODEL_BRIDGE","PORTFOLIO_PARAMETER_REGISTER","VOI_AND_UQ_DESIGN"]:
                note = ROOT / "docs" / (stem + ".md")
                if note.exists():
                    st.download_button(stem.replace("_"," ").title(), note.read_bytes(), note.name, "text/markdown")


