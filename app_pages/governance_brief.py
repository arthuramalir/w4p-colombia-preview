"""An additive Home brief for current governance questions and saved case reviews."""
import streamlit as st
from app_pages.care_governance import QUESTION, saved_records, evidence_snapshot


def render_brief():
    records, errors = saved_records()
    with st.container(border=True):
        st.subheader("Governance brief")
        st.markdown("**Current worked case · Care and access in Necoclí**")
        st.write(QUESTION)
        left, right = st.columns(2)
        with left:
            st.markdown("**Evidence available**")
            st.write("Four passages from two documents, three mapped associations, and one contrasting individual account. "
                     "These support a bounded discussion; they do not establish a proven intervention.")
            st.markdown("**Changes and review history**")
            if records:
                latest = records[0]
                description = latest.get("assessment", {}).get("status", latest.get("disposition", "Draft"))
                st.write(f"Latest local {latest['kind']}: {description}.")
                st.caption(f"Mode: {latest['mode']} · saved {latest['created_utc']} · {latest['record_id'][:8]}. "
                           "A local research record is not an institutional approval or an actual field outcome.")
                decisions = [r for r in records if r["kind"] == "decision"]
                if decisions:
                    st.caption(f"Next recorded implementation review: {decisions[0]['next_review']} · "
                               f"outcome checkpoint: {decisions[0]['outcome_checkpoint']} (planned, not completed).")
                    old = decisions[0]["evidence"]["fingerprints"]
                    current = evidence_snapshot()
                    changed = [name for name, digest in current.items() if old.get(name) != digest]
                    st.caption(f"{len(changed)} evidence/model files differ from the latest saved draft." if changed else
                               "Current evidence/model fingerprints match the latest saved draft.")
            else:
                st.write("No local decision or review has been saved. There is no recorded review baseline for assessing change yet.")
            st.caption("Evidence dates: co-creation proposal in March 2024; listening report in June 2026. "
                       "Their chronology is documented; a change in need or opinion has not been measured.")
        with right:
            st.markdown("**Matters needing review**")
            st.markdown("- Care needs and preferences among attendees and non-attendees.\n"
                        "- Provider capacity and a complete training, delivery and evaluation budget.\n"
                        "- Competing timing/transport and market-constraint explanations.\n"
                        "- Employment follow-up and opinion measures; neither is established for this case.")
            st.markdown("**Next governance action**")
            st.write("Inspect the evidence, compare the three responses, record a draft choice and dissent, then review it against saved criteria.")
        st.page_link("app_pages/investment_example.py", label="Open the worked governance cycle", icon=":material/gavel:")
        st.caption("Mapping and Listening remain descriptive. The complete worked outcome review is explicitly synthetic; "
                   "it demonstrates how a decision could be revised when participation improves but fairness and follow-up disappoint.")
    if errors:
        st.warning("Some local case records need inspection: " + "; ".join(errors))
