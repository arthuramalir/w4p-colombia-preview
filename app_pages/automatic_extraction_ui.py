"""Display saved automatic extraction runs without invoking inference on reruns."""
from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app_pages.perspective_ui import CATEGORY, STATUS, perspective_card, source_detail
from semantic_pipeline.automatic_results import cluster_propositions, fingerprint_runs, flatten, list_runs, load_run

METHODS = {"Language model": "llm", "Hyperbase converter": "hyperbase", "Lexical baseline": "lexical"}


@st.cache_data(show_spinner=False, max_entries=4)
def saved_run(root, run_id, snapshot):
    return load_run(Path(root), run_id=run_id)


@st.cache_data(show_spinner=False, max_entries=8)
def grouped_readings(records_json):
    return cluster_propositions(pd.read_json(StringIO(records_json), orient="records"))


def proposition_table(result):
    records = []
    for prop in result.get("propositions", []):
        reading = prop.get("reading_en") or "English rendering unavailable; inspect retained source fragments."
        records.append({"English proposition": reading, "Role": CATEGORY.get(prop.get("role"), prop.get("role")),
                        "Status": STATUS.get(prop.get("event_status"), prop.get("event_status")),
                        "Subject": prop.get("subject_en") or "Not specified in English",
                        "Relation": prop.get("relation_en") or "Not specified in English",
                        "Object": prop.get("object_en") or "Not specified in English",
                        "Evidence spans": len(prop.get("evidence", [])), "Negated": str(prop.get("negated", "unknown"))})
    return pd.DataFrame(records)


def show_result(result, *, label, passage):
    st.markdown("**" + label + "**")
    if not result:
        st.info("No saved output for this passage and method in this run.")
        return
    st.caption(f"Execution: {result.get('status', 'unknown')} · {len(result.get('propositions', []))} propositions")
    table = proposition_table(result)
    if not table.empty:
        st.dataframe(table, hide_index=True, width="stretch", row_height=85,
                     alt="Automatically extracted propositions with event status and evidence-span counts")
    elif not result.get("errors"):
        st.info("The method returned no propositions. This is an abstention, not evidence that the source contains no relevant information.")
    for error in result.get("errors", []):
        st.warning(str(error))
    with st.expander("Inspect grounding, attribution and conditions"):
        for index, prop in enumerate(result.get("propositions", []), 1):
            st.markdown(f"**Proposition {index}**")
            st.write(prop.get("reading_en") or prop.get("reading_es") or "No complete rendering")
            attribution = prop.get("attribution", {})
            st.caption("Source voice: " + str(attribution.get("source_voice", "unknown")) +
                       " · Reporter: " + str(attribution.get("reporter_en") or "Not specified") +
                       " · Speaker: " + str(attribution.get("speaker_en") or "Not specified"))
            st.write({"conditions": prop.get("conditions_en", []), "negation": prop.get("negation_en", []),
                      "time": prop.get("time_en"), "about": attribution.get("about_en")})
            for evidence in prop.get("evidence", []):
                st.code(evidence.get("text", ""), language=None, wrap_lines=True)
                st.caption(f"Exact source characters {evidence.get('start')}–{evidence.get('end')} (end exclusive)")
        st.json(result.get("metadata", {}), expanded=False)


def render_automatic(data, filtered, pid, row, root):
    st.subheader("Automatic extraction · compare actual method outputs")
    st.caption("Open Extraction review above for the English audit of the November 10 run. "
               "Worked governance case follows one finding through to a feedback question.")
    st.caption("Original Spanish passages → multiple source-grounded propositions → English readings → automatic candidate groups. "
               "The earlier assistant annotations remain a development reference and are not used as extraction answers or clustering labels.")
    st.caption("The shared filters above use existing sample annotations to choose passages. Automatic groups below use only the selected method's generated proposition text.")
    runs = list_runs(root)
    if not runs:
        st.info("No automatic run is saved yet. The existing annotation prototype is still available in the other tabs.")
        st.code("python -m semantic_pipeline.extract --model qwen2.5-coder:3b --parse-all-hyperbase --num-predict 700", language="powershell")
        return
    run_ids = [r["run_id"] for r in runs]
    if st.session_state.get("auto_run") not in run_ids:
        st.session_state["auto_run"] = run_ids[0]
    controls = st.columns([3, 1], vertical_alignment="bottom")
    run_id = controls[0].selectbox("Saved extraction run", run_ids, key="auto_run")
    controls[1].button("Refresh results", icon=":material/refresh:", key="auto_refresh")
    run = saved_run(str(root), run_id, fingerprint_runs(root))
    manifest = run.get("manifest", {})
    st.caption("Run status: " + str(manifest.get("status", "unknown")) + " · " + run_id)
    provider = manifest.get("contract", {}).get("provider", {})
    if provider:
        st.caption("Local model: " + str(provider.get("model", "unknown")) +
                   " · Prompt: " + str(provider.get("prompt_version", "unknown")))
    total = manifest.get("sample_size", 0)
    if total:
        progress = min(int(manifest.get("progress", 0)), int(total))
        converted = min(int(manifest.get("converter_progress", 0)), int(total))
        st.progress(progress / total, text=f"Language-model passages {progress}/{total} · converter passages {converted}/{total}")
    for warning in run.get("warnings", []):
        st.warning(warning)
    results = run.get("results", {})
    diagnostic_rows = []
    for method, label in [("llm", "Language model"), ("hyperbase", "Hyperbase converter"), ("lexical", "Lexical baseline")]:
        values = list(results.get(method, {}).values())
        diagnostic_rows.append({"Method": label, "Saved passages": len(values),
                                "With propositions": sum(bool(x.get("propositions")) for x in values),
                                "Propositions": sum(len(x.get("propositions", [])) for x in values),
                                "Partial": sum(x.get("status") == "partial" for x in values),
                                "Failed / unavailable": sum(x.get("status") in {"failed", "unavailable", "not_run"} for x in values)})
    st.dataframe(pd.DataFrame(diagnostic_rows), hide_index=True, width="stretch",
                 alt="Execution coverage and proposition counts for each automatic extraction method")
    st.caption("Execution and grounding checks are technical diagnostics. They do not measure semantic accuracy or establish which method is better. "
               "The selected run may include development and held-out passages; once inspected, those examples are development material for subsequent tuning.")
    st.caption("A failed Hyperbase conversion can mean an unsupported construction, rather than a parser execution error. Lexical counts are cue mentions, not domain relations.")
    selection = st.segmented_control("Inspect extraction route", list(METHODS), default="Language model", key="auto_method") or "Language model"
    method = METHODS[selection]
    left, right = st.columns(2, gap="large", border=True)
    with left:
        st.markdown("**Reference · current English annotation**")
        perspective_card(row)
        st.caption("Assistant-authored development reading. It is not independent ground truth.")
        st.markdown("**Existing lexical claim baseline**")
        show_result(results.get("lexical", {}).get(pid), label="Lexical output", passage=data["passages"][pid])
    with right:
        show_result(results.get(method, {}).get(pid), label=selection, passage=data["passages"][pid])
    st.markdown("**Method disagreements for this passage**")
    differences = []
    for key, label in [("lexical", "Lexical"), ("llm", "Language model"), ("hyperbase", "Hyperbase")]:
        item = results.get(key, {}).get(pid)
        if item:
            differences.append({"Method": label, "Propositions": len(item["propositions"]),
                                "Event statuses": ", ".join(sorted({p["event_status"] for p in item["propositions"]})) or "None",
                                "Statement roles": ", ".join(sorted({p["role"] for p in item["propositions"]})) or "None",
                                "Unknown speakers": sum(not p["attribution"].get("speaker_en") for p in item["propositions"])})
    st.dataframe(pd.DataFrame(differences), hide_index=True, width="stretch", alt="Differences in extracted proposition counts and status between methods")
    st.caption("Differences are prompts for inspection, not automatically classified as errors. A method can omit a proposition even when its retained quotation matches exactly.")
    with st.expander("English source reading and original evidence"):
        source_detail(data, row, key="auto_source")

    st.subheader("Automatically grouped propositions")
    st.caption("Groups are built from generated English proposition text using TF-IDF and fixed-seed KMeans. "
               "Labels quote a representative proposition. They are candidate problem framings, not discovered social coalitions or a measure of conflict.")
    allowed = set(filtered.passage_id)
    scoped = {method: {p: r for p, r in results.get(method, {}).items() if p in allowed}}
    frame = flatten(scoped, data["passages"])
    if frame.empty:
        st.info("No grounded propositions are available for grouping in this method and filter selection.")
    else:
        groups = grouped_readings(frame.to_json(orient="records", force_ascii=False))
        grouped = groups["rows"]
        summary = groups["groups"]
        if summary.empty:
            st.info("No English proposition readings available for grouping; partial Spanish output remains inspectable above.")
        else:
            chart = alt.Chart(summary).mark_bar(color="#4e6e58").encode(
                x=alt.X("sources:Q", title="Distinct documents / accounts"),
                y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
                tooltip=["label:N", "propositions:Q", "passages:Q", "sources:Q"],
            ).properties(height=max(180, len(summary) * 45))
            st.altair_chart(chart, width="stretch", alt="Distinct source coverage of automatically generated proposition groups")
            st.dataframe(summary, hide_index=True, width="stretch", row_height=65,
                         alt="Automatic candidate groups with proposition, passage and distinct source counts")
            group_ids = summary.cluster.tolist()
            group_names = summary.set_index("cluster").label.to_dict()
            chosen = st.selectbox("Read an automatically generated group", group_ids, key="auto_cluster",
                                  format_func=lambda n: str(group_names[n])[:150])
            members = grouped[grouped.cluster.eq(chosen)]
            display_cols = [c for c in ["reading_en", "role", "event_status", "passage_id", "source_unit"] if c in members]
            st.dataframe(members[display_cols], hide_index=True, width="stretch", row_height=75,
                         alt="Generated propositions belonging to the selected automatic group")
            st.caption("Use the passage ID to select its source above. One source can contribute several propositions; source counts are deduplicated within each group.")
            st.json(groups.get("metadata", {}), expanded=False)
    with st.expander("Run provenance · model, prompt, parser and input fingerprints"):
        st.json(manifest, expanded=False)
        st.code("python -m semantic_pipeline.extract --model qwen2.5-coder:3b --parse-all-hyperbase --num-predict 700", language="powershell")
        st.caption("Extraction runs explicitly from the command line. Opening this page only reads saved results and does not trigger model calls.")
    payload = {"manifest": manifest, "results": {m: {p: r for p, r in values.items() if p in allowed} for m, values in results.items()},
               "scope": "Current UI filters; automatically generated draft outputs, not semantic gold"}
    st.download_button("Download automatic method outputs", json.dumps(payload, ensure_ascii=False, indent=2),
                       file_name="work4progress_automatic_extraction.json", mime="application/json", key="auto_download")
