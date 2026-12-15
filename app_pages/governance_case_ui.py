"""Worked case on the comparison page, available independently of local run files."""
from __future__ import annotations

import streamlit as st

from semantic_pipeline.governance_case import case_markdown, load_case


def render_governance_case() -> None:
    case = load_case()
    source = case["source"]
    extraction = case["extraction"]
    st.header(case["title"])
    for i, step in enumerate(case["steps"], start=1):
        st.subheader(f"{i}. {step['title']}")
        st.caption(step["status"])
        if i == 1:
            st.write(step["body"])
            st.caption(f"{source['record_title_en']} · PDF viewer page {source['viewer_page']} · {source['record_key']}")
            with st.expander("Original Spanish excerpt and source reference"):
                st.code(source["text_es"], language=None, wrap_lines=True)
                st.text(source["pdf_filename"])
                st.caption(f"Attachment {', '.join(source['attachment_ids'])} · {source['passage_id']}")
            continue
        if i == 2:
            for p in extraction["propositions"]:
                st.markdown(f"> {p['reading_en']}")
            st.caption(f"Verbatim saved output · {extraction['model']} · {extraction['run_id']}")
        st.write(step["body"])
        if i == 4:
            for item in case["actor_context"]["mentions"]:
                st.caption(f"Passage name match · {item['label']} · {item['actor_id']}")
            for item in case["actor_context"]["recorded_actors"]:
                st.caption(f"Recorded {item['role']} · {item['label']} · {item['actor_id']} · {item['record_key']}")
        if i == 6:
            st.write(case["feedback"]["record"])
            st.write(case["feedback"]["review"])
            st.caption(case["feedback"]["status"])
    st.download_button("Download worked case", case_markdown(case), file_name="milk-quality-and-buyers.md",
                       mime="text/markdown", key="milk_buyer_download")
