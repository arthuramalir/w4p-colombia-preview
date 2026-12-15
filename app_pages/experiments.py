"""Decision experiments with separate material and opinion consequences."""
import json
import pandas as pd
import altair as alt
import streamlit as st
from app_pages.experiment_model import DEFAULTS, GROUPS, simulate, bundle, load_bundle
from app_pages.study_context import context, scope_caption

st.title("Decision experiments")
st.write("Test how an assumed change in access, delivery and communication could affect participation "
         "and perceived fairness. Inspect the mechanisms, compare alternatives, and save a reproducible experiment.")
scope_caption(experiment=True)
ctx = context()
focus = st.session_state.experiment_focus
if focus:
    st.markdown(f"**Mapping focus:** {focus['entity_label']}")
    st.caption(f"Listening record: {focus['record_id'] or 'none selected'} · {focus['connection_basis']}")
    if focus.get("question"):
        st.write(focus["question"])
    fields = ["zone", "issue", "period", "include_undated", "snapshot"]
    if json.dumps({k: focus["context"].get(k) for k in fields}, default=str, sort_keys=True) != json.dumps({
        k: ctx.get(k) for k in fields}, default=str, sort_keys=True):
        st.warning("The study scope has changed since this evidence focus was selected. The experiment retains "
                   "that original focus and exports both scopes. Revisit Structure & Story to select new evidence.")
else:
    st.caption("No evidence focus selected. You can test this synthetic mechanism now or carry a focus from Structure & Story.")

with st.expander("Load a saved experiment"):
    uploaded = st.file_uploader("Experiment JSON", type=["json"], key="experiment_upload")
    if uploaded is not None and st.button("Load parameters and evidence focus"):
        try:
            saved = load_bundle(uploaded.getvalue().decode("utf-8"))
            st.session_state.experiment_focus = saved.get("focus")
            for name, value in saved["parameters"].items():
                st.session_state[f"experiment_{name}"] = value
            scope = saved["study_context"]
            st.session_state["loaded_experiment_snapshot"] = scope["snapshot"]
            from datetime import date
            st.session_state["pending_study_context"] = dict(scope, period=tuple(date.fromisoformat(d) for d in scope["period"]))
            st.rerun()
        except (ValueError, TypeError, KeyError) as exc:
            st.error(f"Could not load the experiment: {exc}")

if st.session_state.get("loaded_experiment_snapshot", ctx["snapshot"]) != ctx["snapshot"]:
    st.warning("The saved experiment used a different evidence snapshot. Its synthetic trajectories are reproducible, "
               "but the current observed Mapping and Listening files have changed.")

for name, value in DEFAULTS.items():
    st.session_state.setdefault(f"experiment_{name}", value)
st.subheader("Choose the decision and response assumptions")
first = st.columns(3)
parameters = {}
for col, key, label in zip(first, ["access", "delivery", "communication"],
                           ["Access improvement", "Delivery realization", "Communication / expectation signal"]):
    with col:
        parameters[key] = st.slider(label, 0., 1., step=.05, key=f"experiment_{key}", persist_state="session")
second = st.columns(3)
for col, key, label in zip(second, ["responsiveness", "expectation_penalty", "feedback"],
                           ["Opinion response to experience", "Penalty for unmet expectations", "Opinion feedback into participation"]):
    with col:
        parameters[key] = st.slider(label, 0., 1., step=.05, key=f"experiment_{key}", persist_state="session")
a, b, c = st.columns(3)
with a:
    parameters["variant"] = st.selectbox("Opinion mechanism", ["Experience and expectations", "Experience only", "No opinion response"], key="experiment_variant", persist_state="session")
with b:
    parameters["lag"] = st.slider("Implementation lag (quarters)", 0, 4, key="experiment_lag", persist_state="session")
with c:
    parameters["quarters"] = st.slider("Experiment horizon (quarters)", 1, 12, key="experiment_quarters", persist_state="session")
result = simulate(parameters)
last = result[result.quarter.eq(parameters["quarters"])]
differences = []
for perspective, frame in last.groupby("perspective"):
    f = frame.set_index("arm")
    differences.append({"Perspective": perspective,
                        "Participation difference (pp)": 100 * (f.loc["Decision", "participation"] - f.loc["Baseline", "participation"]),
                        "Perceived-fairness difference (pp of synthetic scale)": 100 * (f.loc["Decision", "perceived_fairness"] - f.loc["Baseline", "perceived_fairness"])})
st.subheader("Material and opinion consequences")
left, right = st.columns(2)
for col, field, title in [(left, "participation", "Material · participation"),
                           (right, "perceived_fairness", "Opinion · perceived fairness")]:
    with col:
        st.markdown(f"**{title}**")
        chart = alt.Chart(result).mark_line(strokeWidth=2).encode(
            x=alt.X("quarter:Q", title="Quarter after experiment start", axis=alt.Axis(tickMinStep=1)),
            y=alt.Y(f"{field}:Q", title="Synthetic 0–1 scale", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("perspective:N", title="Synthetic perspective", legend=alt.Legend(orient="bottom")),
            strokeDash=alt.StrokeDash("arm:N", title="Scenario", legend=alt.Legend(orient="bottom")),
            tooltip=["perspective:N", "arm:N", "quarter:Q", alt.Tooltip(f"{field}:Q", format=".3f")],
        ).properties(height=270)
        st.altair_chart(chart, width="stretch")
st.dataframe(pd.DataFrame(differences).round(2), hide_index=True, width="stretch")
st.caption("Both perspective groups and all starting values are invented, with equal display weight. "
           "They are not demographic segments or inferred profiles of the 65 listening records. "
           "Favorable opinion change is an outcome to inspect, not an automatic objective. No employment or financial return is predicted.")

with st.expander("Mechanisms and initial states", expanded=False):
    st.markdown("After the implementation lag, **experience = access × delivery**. Participation changes through "
                "that experience and the previous quarter's fairness change. Perceived fairness changes through "
                "experience and, in the expectations variant, a penalty when the communication signal exceeds delivered experience.")
    st.code("fairness_next = clip(fairness + response × experience × (1 − fairness) − penalty × unmet_expectations)\n"
            "participation_next = clip(participation + experience × (1 − participation) + feedback × (fairness_previous − fairness_initial))")
    st.caption("These are owner-visible toy mechanisms, not fitted causal equations or the full planned opinion model. "
               "The no-opinion-response variant freezes opinion and isolates the material channel. "
               "Zero access and zero communication reproduce baseline exactly.")
    st.json(GROUPS)

saved = bundle(parameters, focus, ctx)
st.caption(f"Experiment {saved['experiment_id']} · {saved['model_version']} · deterministic, no random sampling")
c1, c2 = st.columns(2)
with c1:
    st.download_button("Save experiment setup (JSON)", json.dumps(saved, indent=2, default=str).encode(),
                       f"experiment_{saved['experiment_id']}.json", "application/json")
with c2:
    st.download_button("Download synthetic trajectories (CSV)", result.to_csv(index=False).encode(),
                       f"experiment_{saved['experiment_id']}_SYNTHETIC.csv", "text/csv")
with st.expander("Other decision research and worked examples"):
    st.page_link("app_pages/investment_example.py", label="Worked example · listening to a grant proposition")
    st.page_link("app_pages/employment_outcome.py", label="Employment measurement rehearsal")
    st.page_link("app_pages/financial_layer.py", label="Synthetic costs and package comparison")
    st.page_link("app_pages/scenarios.py", label="Registered rule sensitivity")
