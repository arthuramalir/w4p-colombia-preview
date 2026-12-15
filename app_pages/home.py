#!/usr/bin/env python
"""Work4Progress Colombia — landing page.

One screen, written for an institutional reader (a foundation director or a
regional-economy official), not for the builders. Everything mechanical —
registry internals, run history, neural audits, contracts — lives in the
Engine room section. Source data stay read-only; research decisions can be saved locally.
"""

from __future__ import annotations

import streamlit as st

from app_pages.platform_status import trust_status
from app_pages.governance_brief import render_brief


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode."""
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} — open from the app's navigation menu.")

st.title(":material/tornado: Work4Progress Colombia")
st.caption("GOVERNANCE DASHBOARD · Mapping, Listening, collective interpretation and decisions")
st.caption(
    "Evidence, territory and decision support for the Work4Progress Colombia "
    "programme. Source data stay read-only; draft decisions and reviews can be saved locally. "
    "Every figure is computed from files on disk, and "
    "observed, inferred and synthetic inputs are labelled separately."
)

render_brief()

with st.container(border=True):
    st.info(
        "**What this tool is and is not.** It inspects what the programme's "
        "records show and rehearses choices under explicit assumptions. It does "
        "not forecast outcomes, calculate ROI, or allocate funds. Where the "
        "source data cannot answer a question (individual job transitions, real "
        "costs, causal effects), the app says so and shows the workflow instead "
        "of a number.",
        icon=":material/info:",
    )

    # ─── The labels: the app's core trust device, on screen 1 ────────────────
    st.markdown("#### How to read every number")
    st.markdown(
        "| Label | What it means |\n|---|---|\n"
        "| **SOURCE-BACKED** | Computed from the verified records; its source "
        "document and page are shown. |\n"
        "| **SYNTHETIC** | Invented research inputs or results used to rehearse "
        "the workflow; not observations. |\n"
        "| **ASSUMPTION** | A value a person chose (owner- or committee-set), "
        "recorded with its rationale. |\n"
        "| **NOT COMPUTED** | The honest gap: names the data that would compute "
        "this, instead of showing a number. |"
    )
    st.warning(
        "**What you must not conclude from any page:** a forecast, a "
        "probability, an ROI or causal-impact estimate, or a funding "
        "recommendation. Denser documentation means more was *written* about a "
        "place, not more *happened* there. The full rulebook is one click away:",
        icon=":material/warning:",
    )
    _page_link(
        "app_pages/how_to_trust.py",
        label="How to trust this dashboard",
        icon=":material/fact_check:",
    )

# ─── Governance workflow in the existing four-card layout ──────────────────
st.markdown("### How we work: understand, decide and review")
workflow = [
    (
        "1 · Mapping",
        "Inspect actors, initiatives, relationships and recorded activity over time. "
        "Distinguish the documented ecosystem from gaps in its coverage.",
    ),
    (
        "2 · Listening",
        "Read recorded experiences, aspirations and differing perspectives. "
        "Keep individual accounts distinct from institutional summaries.",
    ),
    (
        "3 · Interpret together",
        "Connect Mapping and Listening, compare explanations and preserve "
        "disagreement. Source evidence and proposed mechanisms remain distinguishable.",
    ),
    (
        "4 · Decide and review",
        "Compare options, costs, material outcomes and opinion assumptions. "
        "Record responsibility, dissent and the evidence that would change the choice.",
    ),
]
for column, (title, description) in zip(st.columns(len(workflow), gap="small"), workflow):
    with column:
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown(description)

# ─── Three doors: the reader's own question decides where they go ────────────
st.markdown("### Where do you want to start?")
c1, c2, c3 = st.columns(3, gap="medium")

with c1:
    with st.container(border=True):
        st.markdown("#### :material/map: The territory")
        st.markdown(
            "What has been documented in **Necoclí, Cartagena and Bogotá** — "
            "themes by zone, the partners present, and the voices behind the "
            "evidence, each traceable to its source sentence."
        )
        _page_link("app_pages/thematic_map.py", label="Open the thematic map",
                     icon=":material/arrow_forward:")
        _page_link("app_pages/network_visualization.py", label="See actors & networks",
                     icon=":material/arrow_forward:")
        _page_link("app_pages/ecosystem_brief.py", label="Open Mapping · Ecosystem overview",
                     icon=":material/arrow_forward:")

with c2:
    with st.container(border=True):
        st.markdown("#### :material/description: What the records show")
        st.markdown(
            "The full verified corpus — **2,004 claims**, each traced to PDF, "
            "page and API record — with its semantic space, provenance chain "
            "and data-quality caveats."
        )
        _page_link("app.py", label="Inspect the evidence",
                     icon=":material/arrow_forward:")
        _page_link("app_pages/perceptions.py", label="Open Listening · Perceptions",
                     icon=":material/arrow_forward:")

with c3:
    with st.container(border=True):
        st.markdown("#### :material/gavel: The decisions")
        st.markdown(
            "The worked governance cycle, employment measurement, cost-and-consequence "
            "packages, explicit opinion assumptions and review records."
        )
        _page_link("app_pages/investment_example.py", label="Work through one governance case",
                     icon=":material/arrow_forward:")
        _page_link("app_pages/employment_outcome.py",
                     label="Outcome: paid work at 12 months",
                     icon=":material/arrow_forward:")
        _page_link("app_pages/financial_layer.py", label="Compare costs & packages",
                     icon=":material/arrow_forward:")

# ─── One status line, not a dashboard of internals ───────────────────────────
# Same fail-closed source as the sidebar and the trust page
# (platform_status.trust_status) — the three surfaces can never disagree.
ts = trust_status()
_bits = []
for _item in (ts["evidence"], ts["guards"], ts["audit"]):
    _bits.append(f"{_item['label']} ({_item['state']})" if _item["state"] != "ok"
                 else _item["label"])
st.caption(
    "Right now: " + " · ".join(_bits) + ". What these checks mean → "
    ":material/fact_check: **How to trust this dashboard**. Deep detail → "
    ":material/handyman: **Technical appendix**."
)


with st.expander("Integrated time, listening links and opinion experiments"):
    st.markdown("- **Mapping · Ecosystem overview → Time & activity:** source-date timeline and scoped actor graph.\n"
                "- **Listening · Perceptions → Recorded accounts & time:** inspect accounts within a selected period.\n"
                "- **Structure & Story → Mapping–Listening links:** inspect recorded associations and thematic candidates.\n"
                "- **Decisions → Opinion & participation experiment:** test a synthetic feedback mechanism alongside the existing decision modules.")
