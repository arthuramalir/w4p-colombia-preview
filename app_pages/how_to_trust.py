#!/usr/bin/env python
"""How to trust this dashboard — the plain-language governance page.

The one screen that answers, without codenames: where do numbers come from,
what is checked automatically while you read, what each label means, and what
you must NOT conclude. Read-only; live status comes from the same
fail-closed helper the sidebar and Home use (platform_status.trust_status),
so this page can never show a cleaner state than the sidebar does.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app_pages.platform_status import trust_status  # noqa: E402


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode."""
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} — open from the app's navigation menu.")


st.title(":material/fact_check: How to trust this dashboard")
st.caption(
    "Sixty seconds of reading, no technical background needed. This page is "
    "the rulebook for the whole app: what the labels mean, what gets checked "
    "automatically while you read, and what these numbers can never tell you."
)

# ─── 1 · The labels — the app's core trust device ────────────────────────────
st.subheader("1 · Every number carries one of four labels")
st.markdown(
    "| Label | What it means | What you may do with it |\n|---|---|---|\n"
    "| **SOURCE-BACKED** | Computed from the verified records — the source "
    "sentence, document and page are shown. | Quote it, and check its source. |\n"
    "| **SYNTHETIC** | A rehearsal value: invented on purpose to rehearse the "
    "workflow, always a range, never a point. | Use it to understand the "
    "process — never as evidence of what will happen. |\n"
    "| **ASSUMPTION** | A value a person chose (owner- or committee-set), "
    "recorded with its rationale in the versioned registry. | Question it — "
    "it is an input to debate, not a finding. |\n"
    "| **NOT COMPUTED** | The honest gap: names the data or engine that would "
    "compute this, instead of showing a number. | Treat it as an open "
    "question, not as zero. |"
)
st.caption(
    "If a figure on any page has no label, treat it as unlabelled and check "
    "the page's own notes before quoting it."
)

# ─── 2 · Where the numbers come from ─────────────────────────────────────────
st.subheader("2 · Where the numbers come from")
st.markdown(
    "The chain from a source document to a figure on a screen:\n\n"
    "1. **Documents in** — programme reports (PDFs) and API records are the "
    "only things read. Nothing enters from the open internet.\n"
    "2. **Claims extracted** — statements are pulled out *with* their origin: "
    "document, page, record ID.\n"
    "3. **Provenance kept** — every claim keeps a link back to its source, so "
    "any count in this app can be traced to the sentences it came from.\n"
    "4. **Gaps stay visible** — where the source data cannot answer (individual "
    "job transitions, real costs, causal effects), the page says NOT COMPUTED "
    "rather than estimating a number.\n\n"
    "**Evidence about people is never treated as the people themselves** — "
    "counts of documents describe what was written, not what happened."
)

# ─── 3 · What is checked automatically, right now ────────────────────────────
st.subheader("3 · What is checked automatically, right now")
try:
    ts = trust_status()
except Exception as exc:  # fail-closed: an unreadable check is not a pass
    ts = None
    st.error(
        f"The health checks could not be read — assume nothing on this page "
        f"({type(exc).__name__}).",
        icon=":material/gpp_maybe:",
    )

if ts is not None:
    checks = [
        ("Evidence base", ts["evidence"], ":material/description:"),
        ("Model guardrails", ts["guards"], ":material/shield:"),
        ("Data-quality audit", ts["audit"], ":material/balance:"),
    ]
    cols = st.columns(len(checks), border=True)
    for col, (name, item, icon) in zip(cols, checks):
        with col:
            st.markdown(f"**{icon} {name}**")
            state = item["state"]
            if state == "ok":
                st.success(item["label"])
            elif state == "warn":
                st.warning(item["label"])
            else:
                st.error(item["label"])
            st.caption(item["meaning"])

    st.markdown(
        "**In plain words:** the first check confirms the evidence is "
        "readable; the second confirms the machine-checked safety rules are "
        "holding (if one broke — or if the files changed after a result was "
        "produced — the app says so instead of hiding it); the third measures "
        "**our own blind spots** — who is missing from the data and how wide "
        "the uncertainty is — and *blocks* suspect data from ranking options. "
        "All three fail closed: if a check itself breaks, the app reports "
        "that, never a green tick it did not earn."
    )

# ─── 4 · What you must NOT conclude ──────────────────────────────────────────
st.subheader("4 · What you must never conclude from this app")
st.markdown(
    "- **Not a forecast.** Outcomes appear as ranges (envelopes), never as one "
    "predicted number — and no probability is attached to any scenario.\n"
    "- **Not an ROI or impact estimate.** The records cannot support causal "
    "effects, so none are claimed; the app rehearses choices, it does not "
    "predict results.\n"
    "- **Not a funding recommendation.** Every ranking ends in a question for "
    "the committee — a person commits, and the app only prepares the record.\n"
    "- **Not a measure of what happened on the ground.** Denser documentation "
    "means more was *written* about a place, not more *happened* there.\n"
    "- **No single score.** There is deliberately no composite index anywhere "
    "here — one blended number would hide a failing check behind a passing one."
)

# ─── 5 · Key words (the eight that recur) ────────────────────────────────────
with st.expander("5 · Key words, in plain language"):
    st.markdown(
        "| Word | Plain meaning |\n|---|---|\n"
        "| **Envelope** | A range of possible outcomes (like a weather band), "
        "not a single forecast. |\n"
        "| **Portfolio** | The set of funding packages a committee compares "
        "under one budget. |\n"
        "| **Package** | One bundle of activities offered to the committee as "
        "a single option, with costs and expected consequences. |\n"
        "| **Hypergraph** | A map where one record can connect several things "
        "at once (a document can link a zone, a partner and a theme). |\n"
        "| **Wind tunnel** | The project's name for its uncertainty engine: "
        "stress-testing decisions against many plausible futures, the way an "
        "airframe is tested before flight — without ever claiming to predict "
        "the weather. |\n"
        "| **Guardrail** | An automatic rule the data must satisfy (e.g. "
        "subgroup counts may not exceed totals); if one breaks, results are "
        "marked as misleading by construction. |\n"
        "| **Bias gate** | The strongest guardrail: data that fails it is "
        "blocked from ranking options until the problem is fixed. |\n"
        "| **Value of information** | Which missing measurement would most "
        "change the decision, and what it would cost to collect it. |"
    )

# ─── 6 · Where to go deeper ──────────────────────────────────────────────────
st.subheader("6 · Where to go deeper")
c1, c2 = st.columns(2)
with c1:
    _page_link(
        "app_pages/bias_audit.py",
        label="Bias audit — every metric, bound and gate",
        icon=":material/balance:",
    )
    _page_link(
        "windtunnel/app_pages/overview.py",
        label="How we handle uncertainty",
        icon=":material/explore:",
    )
with c2:
    _page_link(
        "app_pages/engine_room.py",
        label="Technical appendix — hashes, guards, lineage",
        icon=":material/handyman:",
    )
    _page_link(
        "app_pages/allocation_flow.py",
        label="Quarterly allocation — labels in action",
        icon=":material/gavel:",
    )

st.caption(
    "Written for a governance reader. The mechanics behind every claim on this "
    "page live in docs/BIAS_AUDIT_DESIGN.md and docs/VOI_AND_UQ_DESIGN.md, "
    "and nothing in this app writes to any file."
)
