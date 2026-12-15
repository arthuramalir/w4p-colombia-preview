"""Engine-room experiment: cosine topic proximity versus relational perspectives."""
from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from semantic_pipeline.perspectives import (
    cosine_neighbors, export_comparison, fingerprint, load_comparison, perspective_summary,
)
from app_pages.perspective_ui import (
    CATEGORY, STATUS, issue_label, perspective_card, reading_table, source_detail, source_label,
)

ROOT = Path(__file__).resolve().parents[1]

st.title(":material/psychology: NLP · topics to perspectives")
view = st.segmented_control("View", ["Model comparison", "Extraction review", "Worked governance case", "Nested perspectives"],
                            default="Model comparison", required=True, key="nlp_view", bind="query-params")
if view == "Nested perspectives":
    from app_pages.nested_semantic_ui import render_nested
    render_nested()
    st.stop()
if view == "Worked governance case":
    from app_pages.governance_case_ui import render_governance_case
    render_governance_case()
    st.stop()
if view == "Extraction review":
    from app_pages.extraction_review_ui import render_extraction_review
    render_extraction_review()
    st.stop()

st.caption("Engine room experiment · compare your existing semantic model with a perspective layer inspired by the INVI example.")
st.info("Current readings are accepted as working inputs. Explore in English; original evidence remains attached. "
        "Automatic extraction compares actual model and converter outputs; the earlier assistant-authored mappings remain a separate development reference.")


@st.cache_data(show_spinner=False, max_entries=3)
def cached_comparison(snapshot):
    return load_comparison(ROOT)


data = cached_comparison(fingerprint(ROOT))
rows = data["rows"]
if rows.empty:
    st.warning("No evaluation passages are available. Build the local sample with `python -m semantic_pipeline build --skip-models`.")
    st.stop()
for warning in data.get("warnings", []):
    st.warning(warning)

meta = data["metadata"]
with st.container(horizontal=True):
    st.metric("Passages in this experiment", len(rows), border=True)
    st.metric("Distinct documents / accounts", rows.source_unit.nunique(), border=True)
    st.metric("Existing-vector coverage", f"{int(rows.has_old_vector.sum())} / {len(rows)}", border=True)
    st.metric("Saved Hyperbase examples", int(rows.has_hyperbase.sum()), border=True,
              help="Original eight-passage pilot. The Automatic extraction tab separately shows full-sample parser/converter coverage.")
st.caption("Fixed 80-passage development sample when available; not the whole dashboard corpus. "
           "Counts describe recorded material, not population prevalence. This page has its own filters; sidebar study scope does not apply.")

with st.container(border=True):
    cols = st.columns(3)
    topics = sorted({t for values in rows.topics for t in values})
    territories = sorted({t for values in rows.territories for t in values})
    topic = cols[0].selectbox("Topic", ["All topics"] + topics, key="nlp_topic")
    territory = cols[1].selectbox("Territory", ["All territories", "Not recorded"] + territories, key="nlp_territory")
    voice = cols[2].selectbox("Source type", ["All sources", "Institutional documents", "Recorded Listening accounts"], key="nlp_voice")
    search = st.text_input("Search English readings and perspectives", placeholder="For example: care, buyers, repayment, training", key="nlp_search")
    parsed_only = st.checkbox("Only original Hyperbase pilot passages", key="nlp_parsed_only")

filtered = rows.copy()
if topic != "All topics":
    filtered = filtered[filtered.topics.map(lambda ts: topic in ts)]
if territory == "Not recorded":
    filtered = filtered[filtered.territories.map(len).eq(0)]
elif territory != "All territories":
    filtered = filtered[filtered.territories.map(lambda ts: territory in ts)]
if voice != "All sources":
    filtered = filtered[filtered.source_kind.eq("document") if voice == "Institutional documents" else ~filtered.source_kind.eq("document")]
if search.strip():
    filtered = filtered[(filtered.summary_en.fillna("") + " " + filtered.perspective_en.fillna("")).str.contains(search.strip(), case=False, regex=False)]
if parsed_only:
    filtered = filtered[filtered.has_hyperbase]
if filtered.empty:
    st.info("No passages match these filters. Broaden the topic, source type or search.")
    st.stop()
st.caption(f"Showing {len(filtered)} passages from {filtered.source_unit.nunique()} distinct source units.")

options = filtered.passage_id.tolist()
if st.session_state.get("nlp_passage") not in options:
    # Fixed sample order keeps method comparisons on the same initial passage.
    st.session_state["nlp_passage"] = options[0]
labels = filtered.set_index("passage_id").summary_en.to_dict()
pid = st.selectbox("Inspect the same passage in both models", options, key="nlp_passage",
                   format_func=lambda p: labels[p][:135])
row = filtered[filtered.passage_id.eq(pid)].iloc[0].to_dict()

compare, landscape, methods, automatic = st.tabs(
    ["Old vs annotations", "Annotation landscape", "Hyperbase pilot & sources", "Automatic extraction"],
    default="Automatic extraction", key="nlp_tabs", on_change="rerun",
)

if automatic.open:
    with automatic:
        from app_pages.automatic_extraction_ui import render_automatic
        render_automatic(data, filtered, pid, row, ROOT)

if compare.open:
    with compare:
        old, new = st.columns(2, gap="large", border=True)
        with old:
            st.subheader("Old · semantic proximity")
            st.caption("Multilingual MiniLM → cosine similarity → nearest-neighbour graph → Louvain.")
            st.markdown("**What is this passage about, and what text is nearby?**")
            st.write(data["passages"].get(pid, {}).get("gloss_en") or row["summary_en"])
            st.markdown("**Existing primary issue:** " + issue_label(row.get("old_issue")))
            community = row.get("old_community")
            st.caption("Existing Louvain community: " + (str(community) if pd.notna(community) and community != "" else "Not indexed"))
            neighbours = cosine_neighbors(data, pid, limit=5, candidate_ids=options)
            if neighbours.empty:
                st.info("No comparable production vectors in this selection. Recorded Listening fields and unmatched passages have no legacy vector; no substitute score is invented.")
            else:
                display = neighbours[["summary_en", "cosine", "status"]].copy()
                display["status"] = display.status.map(STATUS).fillna(display.status)
                display.columns = ["Nearby English reading", "Cosine", "Statement status"]
                st.dataframe(display, hide_index=True, width="stretch", row_height=65,
                             column_config={"Cosine": st.column_config.NumberColumn(format="%.3f")},
                             alt="Actual legacy embedding neighbours among the filtered evaluation passages")
            st.caption("Ranks use saved production vectors for matched legacy claim IDs within this sample. "
                       "Multiple claim vectors are averaged and normalised per passage. Existing community labels come from the full old graph. "
                       "Text proximity does not establish agreement or successful action.")
        with new:
            st.subheader("Reference · annotated meaning & perspective")
            st.caption("English source reading → explicit relation and status → perspective → intervention question.")
            st.markdown("**What is being asserted, and what does it suggest investigating?**")
            perspective_card(row)
            st.markdown("**Question for initiative design**")
            st.write(row.get("decision_question_en") or "What would help examine this account?")
            st.caption("This question is an analytical addition. The relation records a source assertion, not an estimated causal effect.")
        st.subheader("Related topic, different statements")
        related = filtered[filtered.topics.map(lambda ts: bool(set(ts) & set(row["topics"])))]
        st.dataframe(reading_table(related), hide_index=True, width="stretch", row_height=65,
                     alt="Different statement roles and perspectives within related topics")
        st.caption("Shared topics can contain barriers, proposals and reported activities. These differences do not automatically constitute conflict.")

if landscape.open:
    with landscape:
        st.subheader("From recurring subjects to different problem understandings")
        st.caption("These are explicit working perspective labels. Similarity clusters remain available in the old model; no automatic stance classifier is claimed.")
        grouping = st.selectbox("Group the landscape by", ["Shared problem framing", "Perspective", "Topic", "Statement role"], key="nlp_group")
        field = {"Shared problem framing": "perspective_family_en", "Perspective": "perspective_en", "Topic": "topics", "Statement role": "category"}[grouping]
        landscape_rows = filtered.explode("topics") if field == "topics" else filtered
        summary = perspective_summary(landscape_rows, group=field)
        if not summary.empty:
            # Build chart directly from source units: repeated passages never add independent sources.
            counts = landscape_rows.groupby(field).agg(Sources=("source_unit", "nunique"), Passages=("passage_id", "nunique")).reset_index()
            counts["Label"] = counts[field].map(CATEGORY).fillna(counts[field]) if field == "category" else counts[field]
            counts = counts.sort_values(["Sources", "Passages", "Label"], ascending=[False, False, True])
            shown_counts = counts.head(15)
            chart = alt.Chart(shown_counts).mark_bar(color="#4e6e58").encode(
                x=alt.X("Sources:Q", title="Distinct documents / accounts"),
                y=alt.Y("Label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                tooltip=["Label:N", "Sources:Q", "Passages:Q"],
            ).properties(height=max(200, len(shown_counts) * 30))
            st.altair_chart(chart, width="stretch", alt="Number of distinct source documents or accounts supporting each working group")
            if len(counts) > 15:
                st.caption(f"Chart shows the 15 largest of {len(counts)} groups; the full table follows.")
            st.dataframe(summary, width="stretch", hide_index=True, alt="Passage and independent source-unit counts for the selected grouping")
        st.caption("A source may appear in several groups, so group totals overlap. Group sizes reflect this purposive sample, not social support or disagreement rates.")
        family = st.selectbox("Explore a shared problem framing", sorted(filtered.perspective_family_en.unique()), key="nlp_family")
        family_rows = filtered[filtered.perspective_family_en.eq(family)]
        st.dataframe(reading_table(family_rows), hide_index=True, width="stretch", row_height=70,
                     alt="Different propositions within a shared problem framing")
        frame = filtered.copy()
        frame["Old issue"] = frame.old_issue.map(issue_label)
        frame["New statement role"] = frame.category.map(CATEGORY).fillna(frame.category)
        cells = frame.groupby(["Old issue", "New statement role"]).agg(Passages=("passage_id", "nunique")).reset_index()
        st.markdown("**What the new layer adds inside the old issue labels**")
        crosswalk = alt.Chart(cells).mark_rect().encode(
            x=alt.X("New statement role:N", title=None, axis=alt.Axis(labelAngle=-30)),
            y=alt.Y("Old issue:N", title=None), color=alt.Color("Passages:Q", scale=alt.Scale(scheme="oranges")),
            tooltip=["Old issue:N", "New statement role:N", "Passages:Q"],
        )
        st.altair_chart(crosswalk, width="stretch", alt="Old issue categories divided into the new statement roles")
        perspective = st.selectbox("Read the accounts behind a perspective", sorted(filtered.perspective_en.unique()), key="nlp_perspective")
        selected = filtered[filtered.perspective_en.eq(perspective)]
        st.dataframe(reading_table(selected), hide_index=True, width="stretch", row_height=70,
                     alt="English accounts behind the selected perspective")
        st.caption("Choose a passage in the shared selector above, then open Hyperbase pilot & sources to inspect its evidence.")

if methods.open:
    with methods:
        evidence, method = st.columns([1.2, 1], gap="large")
        with evidence:
            st.subheader("Evidence behind this interpretation")
            source_detail(data, row, key="nlp_evidence")
        with method:
            st.subheader("Where Hyperbase fits")
            st.write("The saved AlphaBeta experiment parses Spanish sentence structure into semantic hyperedges. "
                     "It complements similarity search; it has not automatically generated the English perspective mappings on this page.")
            parsed = data["hyperbase"].get(pid)
            if parsed:
                st.success("This passage has a saved Hyperbase test output.")
                st.caption("A successful source-aligned parse shows technical execution; it is not a semantic accuracy score.")
                st.markdown("**English relation proposed for this passage**")
                perspective_card(row)
                with st.expander("Inspect the actual saved parser output"):
                    for item in parsed.get("parses", []):
                        st.code(item.get("edge", ""), language=None, wrap_lines=True)
                        st.caption("Source alignment: " + str(item.get("source_alignment", {}).get("status", "unknown")))
            else:
                st.info("This passage was not in the eight-passage Hyperbase test. Its working mapping is available without a parse.")
            parsed_ids = [p for p in options if p in data["hyperbase"]]
            if parsed_ids:
                st.markdown("**Saved Hyperbase examples in the current filters**")
                for example in parsed_ids:
                    st.caption(labels[example][:180])
            st.markdown("**Implemented method boundary**")
            st.write("This reference view shows saved MiniLM vectors, assistant-authored English mappings and the original eight-passage parser pilot. "
                     "The Automatic extraction tab separately shows actual local language-model inference and Hyperbase domain conversion. "
                     "There is no validated INVI scoring formula.")

st.divider()
with st.expander("How this supports Mapping → Listening → initiatives", expanded=False):
    st.write("Use recorded actor context to situate an account, inspect its explanation or proposed response, and formulate an initiative question. "
             "Keep a source assertion separate from an analyst's hypothesis and a reported action separate from a measured effect. "
             "This prototype explores causes, responses and scope; conflict requires explicit evidence and a 0–100 wickedness scale is not implemented.")
    st.caption("Coverage, source identity and individual versus institutional voice remain visible. Unresolved source identity does not stop provisional interpretation.")

with st.container(horizontal=True):
    st.download_button("Download filtered comparison · JSON", export_comparison(data, filtered),
                       file_name="work4progress_perspective_comparison.json", mime="application/json", key="nlp_json")
    csv = filtered.drop(columns=[c for c in ["mentions", "recorded_actors"] if c in filtered]).to_csv(index=False)
    st.download_button("Download English mappings · CSV", csv, file_name="work4progress_perspective_mappings.csv", mime="text/csv", key="nlp_csv")
    draft = {"kind": "initiative_question_draft", "passage_id": pid, "source_unit": row["source_unit"],
             "method": "assistant_authored_reference_annotation",
             "perspective": row["perspective_en"], "question": row.get("decision_question_en"),
             "status": "owner_accepted_working_interpretation", "effect_estimate": None,
             "source_record_keys": row.get("source_record_keys", []), "snapshot": fingerprint(ROOT)}
    st.download_button("Save reference initiative question", json.dumps(draft, ensure_ascii=False, indent=2),
                       file_name="work4progress_initiative_question.json", mime="application/json", key="nlp_question")
st.caption("Local research workspace · downloads can contain recorded Listening material. "
           "The production corpus, embeddings, review ledger and financial inputs are unchanged.")
