"""English presentation helpers for the isolated perspective comparison."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

STATUS = {
    "reported_state": "Reported situation", "proposed": "Proposed response",
    "reported_action": "Reported action", "reported_outcome": "Reported outcome",
    "expected_outcome": "Expected outcome", "unknown": "Not specified",
}
CATEGORY = {
    "barrier": "Barrier", "explanation": "Explanation", "proposed_response": "Proposed response",
    "reported_action": "Reported action", "reported_outcome": "Reported outcome",
    "resource": "Resource / capacity", "context": "Context",
}
ISSUES = {
    "comercializacion": "Markets & sales", "financiacion": "Finance", "genero": "Gender & care",
    "gobernanza": "Governance", "produccion": "Production", "formacion": "Training",
    "empleo": "Employment", "infraestructura": "Infrastructure", "medio_ambiente": "Environment",
    "tecnologia": "Technology", "innovacion": "Innovation", "asociatividad": "Collective organisation",
    "educacion": "Education", "salud": "Health", "unmapped": "Unmapped",
}


def issue_label(value):
    from perception_analysis import ISSUE_LABELS
    return ISSUES.get(value, ISSUE_LABELS.get(value, str(value or "Not indexed")))


def source_label(row):
    if row.get("source_kind") == "document":
        page = row.get("viewer_page")
        page = f" · viewer page {int(page)}" if pd.notna(page) else ""
        return f"Institutional document{page}"
    return "Recorded Listening account · " + str(row.get("source_field", ""))


def relation_map(row):
    """Render a single interpreted assertion, keeping status on the relation."""
    subject = row.get("subject_en") or "Subject unspecified"
    target = row.get("object_en") or "Target unspecified"
    relation = row.get("relation_en") or "relates to"
    label = relation + "\n" + STATUS.get(row.get("status"), "Not specified")
    dot = ('digraph { graph [rankdir=LR, bgcolor="transparent", margin=0.1]; '
           'node [shape=box, style="rounded,filled", fillcolor="#ecebe3", '
           'color="#8a7a4f", fontcolor="#3d3a2a", fontname="Arial", fontsize=12]; '
           'edge [color="#bb5a38", fontcolor="#3d3a2a", fontname="Arial", fontsize=11]; '
           f'a [label={json.dumps(subject)}]; b [label={json.dumps(target)}]; '
           f'a -> b [label={json.dumps(label)}]; }}')
    st.graphviz_chart(dot, width="stretch", alt="English interpretation of the selected source proposition")


def source_detail(data, row, *, key):
    passage = data["passages"].get(row["passage_id"], {})
    st.markdown("**English source reading**")
    st.write(passage.get("gloss_en") or row.get("summary_en", "English reading unavailable"))
    st.caption("English gloss and relation mapping are assistant-authored working interpretations, accepted for this prototype.")
    st.markdown("**Source reference**")
    st.write(source_label(row))
    if row.get("source_pdf"):
        st.code(row["source_pdf"], language=None, wrap_lines=True)
    records = row.get("source_record_keys") or []
    if records:
        st.caption("Programme records: " + ", ".join(records))
    st.caption(f"Source identity: {row.get('identity_status', 'unknown')} · "
               f"Quote matching: {row.get('quote_match', 'unknown')} · source unit {str(row.get('source_unit', ''))[:24]}")
    st.caption("Passage ID: " + row["passage_id"])
    if st.toggle("Show original Spanish and context", key=key + "_spanish"):
        st.write(passage.get("text_es", ""))
        st.caption("Surrounding source context")
        st.write(passage.get("context_es") or "No additional context saved.")
    mentions = row.get("mentions") or []
    recorded = row.get("recorded_actors") or []
    if mentions:
        st.markdown("**Actor-name matches in the passage**")
        st.dataframe(pd.DataFrame(mentions), hide_index=True, width="stretch",
                     alt="Actor mention candidates in the source passage")
    if recorded:
        with st.expander("Actors associated with its programme record"):
            st.dataframe(pd.DataFrame(recorded), hide_index=True, width="stretch",
                         alt="Actors associated with the source record and their recorded roles")
            st.caption("Record association does not identify the speaker, provider or participant in this particular statement.")


def perspective_card(row):
    st.badge(STATUS.get(row.get("status"), "Not specified"), icon=":material/label:")
    st.markdown("**" + str(row.get("perspective_en", "Perspective not mapped")) + "**")
    if row.get("perspective_family_en"):
        st.caption("Shared problem framing: " + row["perspective_family_en"])
    st.write(row.get("summary_en", ""))
    relation_map(row)
    st.caption("Attribution: " + str(row.get("attribution_en") or "Not specified"))
    for label, field in [("Negation retained", "negation_en"), ("Conditions retained", "conditions_en")]:
        values = row.get(field) or []
        if values:
            st.markdown(f"**{label}:** " + "; ".join(values))
    st.caption("Time in the statement: " + str(row.get("time_en") or "Not specified"))


def reading_table(rows):
    frame = rows[["perspective_en", "summary_en", "category", "status", "source_kind"]].copy()
    frame["category"] = frame.category.map(CATEGORY).fillna(frame.category)
    frame["status"] = frame.status.map(STATUS).fillna(frame.status)
    frame["source_kind"] = frame.source_kind.map({"document": "Institutional document", "listening": "Recorded account", "perception": "Recorded account"}).fillna("Recorded account")
    return frame.rename(columns={"perspective_en": "Perspective", "summary_en": "English reading",
                                 "category": "Statement role", "status": "Status", "source_kind": "Source type"})
