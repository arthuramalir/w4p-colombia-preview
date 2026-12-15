"""English inspection of previously rejected passages and retained propositions."""
import pandas as pd
import streamlit as st

from semantic_pipeline.checkpoint import load_checkpoint


def label(value):
    return value.replace("_", " ").capitalize()


def render_extraction_review():
    _, review, retry = load_checkpoint()
    st.header("English extraction review")
    st.caption(f"Saved {review['model']} experiment · 10 November 2026 · {review['run_id']}")
    failed_tab, meaning_tab = st.tabs(["Rejected passages", "Retained meanings"])
    with failed_tab:
        st.subheader("What happened to the rejected quotations?")
        st.write(f"The original model returned accepted quotations for "
                 f"{retry['original_passages_with_propositions']} of {retry['baseline_passages']} passages. "
                 f"The retry gave the same model each of the {retry['paired_passages']} rejected passages "
                 "in isolation and requested at most one claim. Each quotation still had to match a unique source span.")
        causes = retry["original_passages_by_quote_diagnostic_overlapping"]
        st.table(pd.DataFrame([{"Reason in the original reply": label(k), "Passages": n}
                               for k, n in causes.items()]), hide_index=True,
                 alt="Historical reasons for rejecting quotations")
        st.caption("A passage can appear under two reasons.")
        dispositions = " · ".join(f"{label(k)}: {n}" for k, n in retry["retry_dispositions"].items())
        st.write(f"Retry results · {dispositions}")
        judgments = " · ".join(f"{label(k)}: {n}" for k, n in retry["review_dispositions"].items())
        st.write(f"English review of the replies · {judgments}")
        rows = retry["rows"]
        selected = st.selectbox("Inspect a retried passage", range(len(rows)), key="nlp_retry_review",
                                format_func=lambda i: rows[i]["source_reading"]["reading_en"])
        row = rows[selected]
        st.markdown("**Working English source reading**")
        st.write(row["source_reading"]["reading_en"])
        st.caption(row["source_reading"]["attribution_en"])
        st.write("Original quotation check · " + ", ".join(label(v) for v in row["original_quote_diagnostics"]))
        st.write("Retry · " + label(row["retry_disposition"]) + " · " + label(row["review"]["disposition"]))
        st.write(row["review"]["note_en"])
        st.caption(row["source_reading"]["limits_en"])
        st.code(row["passage_id"], language=None)
    with meaning_tab:
        st.subheader("What did the retained statements mean?")
        st.write(review["selection_en"])
        st.caption(f"Original run · {review['population']['retained_propositions']} retained propositions "
                   f"in {review['population']['passages_with_output']} passages")
        cards = review["reviews"]
        selected = st.selectbox("Inspect a retained statement", range(len(cards)), key="nlp_meaning_review",
                                format_func=lambda i: cards[i]["title_en"])
        card = cards[selected]
        st.caption(card["source_locator"])
        left, right = st.columns(2, border=True)
        left.markdown("**Saved model reading**")
        left.write(card["model"]["reading_en"])
        left.caption(label(card["model"]["event_status"]))
        right.markdown("**Working English reading**")
        candidate = card["candidate"]
        right.write(candidate["reading_en"])
        right.caption(label(candidate["event_status"]))
        st.write(candidate["attribution_en"])
        for finding in card["findings"]:
            st.markdown(f"**{label(finding['dimension'])}** · {finding['explanation_en']}")
        st.caption(card["uncertainty_en"])
        with st.expander("Source evidence and interpretation fields"):
            st.write(card["source_reading_en"])
            for span in card["evidence"]:
                if span["text"]:
                    st.code(span["text"], language=None, wrap_lines=True)
                st.caption(f"Characters {span['start']}–{span['end']} · SHA-256 {span['text_sha256']}")
            st.json({"original": card["model"], "working_reading": candidate, "proposition_id": card["proposition_id"]})
