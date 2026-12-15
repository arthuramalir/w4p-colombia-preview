"""What if the rules change? — registered scenario drafts (direction only).

The counterfactual view: what a registered what-if claims (SOURCE-BACKED),
what is assumed (ASSUMPTION), what the synthetic rule computes (SYNTHETIC —
direction, never magnitude) and what is deliberately absent (NOT COMPUTED).
Drafts are reviewable proposals; they are not decisions and never enter
observed exports. Registration: tools/register_scenario.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "windtunnel"))

import scenarios as scen  # noqa: E402  (windtunnel/scenarios.py)

st.title("What if the rules change?")
st.caption(
    "Registered counterfactual scenarios. A scenario is never an observation: every "
    "element carries its label — SOURCE-BACKED / SYNTHETIC / ASSUMPTION / NOT COMPUTED. "
    "Drafts are reviewable proposals; they are not decisions and never enter observed exports."
)

reg = scen.load_scenario_registry()
if reg.empty:
    st.info("No scenarios registered yet. "
            "`python tools\\register_scenario.py` registers a draft definition.")
    st.stop()

picked = st.selectbox(
    "Registered scenario", reg.itertuples(),
    format_func=lambda r: f"{r.scenario_id} — {r.name}")
d = scen.load_definition(picked.scenario_id)

if d["status"] == "draft":
    badge = ":orange-badge[draft — reviewable, not a decision]"
elif d["status"] == "reviewed":
    m1 = d.get("m1_review", {})
    badge = (f":green-badge[reviewed — M1 by {m1.get('decided_by', '?')}, "
             f"{str(m1.get('decided_utc', ''))[:10]}]")
else:
    badge = d["status"]
st.markdown(f"**{d['scenario_id']}** · {d['name']} · {badge}")
st.markdown(f"*{d['question']}*")

# ─── 1 · SOURCE-BACKED: the corpus claim ────────────────────────────────────
st.subheader("What the records say")
o = d["origin"]
st.markdown(f"> {o['verbatim_es']}")
st.caption(
    f"{o['gloss_en']} — `{o['claim_id']}` · {o['source_pdf']} p.{o['source_page']} · "
    f"{o['source_record']} · modality: {o['modality']} · polarity: {o['polarity']} · "
    f"verified: {o['verified']}")
st.caption(f"Adjudication: {o['adjudication']}")

# ─── 2 · SOURCE-BACKED (external): the policy context ───────────────────────
st.subheader("The policy context")
pc = d["policy_context"]
st.markdown(f"**{pc['law']}** — {pc['what_it_does']}")
st.caption("Lever in this scenario: " + pc["lever_in_scenario"])
st.caption(f"{pc['label']} — " + " · ".join(f"[source]({u})" for u in pc["sources"]))
st.warning(pc["caveat"], icon=":material/info:")

# ─── 3 · The condition being stress-tested ───────────────────────────────────
st.subheader("The condition being stress-tested")
c = d["condition"]
st.markdown(f"**{c['cib_condition']}** — {c['statement']}")
st.caption(c["actor_note"])
st.caption(c["skeleton_status"])

# ─── 4 · SYNTHETIC: the rule, swept ──────────────────────────────────────────
st.subheader("The rule — SYNTHETIC, direction only")
st.markdown(d["rule"]["form"])
theta = d["rule"]["theta"]

col_a, col_b = st.columns(2)
with col_a:
    skill = st.slider(
        "Financial-management skills (synthetic 0–1 scale)",
        0.0, 1.0, 0.5, 0.05)
with col_b:
    n_theta = st.select_slider(
        "θ grid resolution (θ is free — swept, never estimated)",
        options=[5, 7, 11], value=7)

grid = scen.direction_grid(
    skill_steps=25, theta_low=float(theta["range"][0]),
    theta_high=float(theta["range"][1]), theta_steps=n_theta)
pivot = grid.pivot(index="financial_skill", columns="theta", values="direction")
z = pivot.apply(lambda column: column.map({"expansion harms": 0.0, "sign flip (boundary)": 0.5, "expansion helps": 1.0}))
fig = px.imshow(
    z.values,
    x=[f"{t:.2f}" for t in pivot.columns],
    y=[f"{s:.2f}" for s in pivot.index],
    color_continuous_scale=[[0.0, "#c62828"], [0.5, "#f9a825"], [1.0, "#2e7d32"]],
    labels={"x": "θ — skill threshold (ASSUMPTION, free)",
            "y": "financial_skill (ASSUMPTION)",
            "color": "SYNTHETIC direction"},
    title="Where does credit expansion help vs harm? (direction only — no magnitude, no probability)")
fig.update_yaxes(autorange="reversed")
st.plotly_chart(fig, width="stretch")

here = grid[grid.financial_skill == round(skill, 2)].copy()
if here.empty:
    import pandas as pd
    here = pd.DataFrame([
        {"theta": t, "direction": scen.direction(float(skill), float(t))}
        for t in sorted(grid.theta.unique())
    ])
m = st.columns(2)
m[0].metric("θ grid: expansion helps", f"{(here.direction == 'expansion helps').sum()}/{len(here)}")
m[1].metric("θ grid: expansion harms", f"{(here.direction == 'expansion harms').sum()}/{len(here)}")
st.caption(
    f"At financial_skill = {skill:.2f} the sign flips at θ = {skill:.2f}: below it the corpus-stated "
    "resource reading dominates (expansion helps), above it the corpus-stated risk dominates (expansion harms). "
    "WHERE the line sits is the unmeasured part — the corpus states the risk, not its threshold.")

# ─── 5 · ASSUMPTION inputs and NOT COMPUTED absences ─────────────────────────
st.subheader("Inputs and absences")
col_x, col_y = st.columns(2)
with col_x:
    st.markdown("**ASSUMPTION inputs (unmeasured, carried with their ranges)**")
    for ax in d["axes"]:
        st.caption(f"- `{ax['id']}` — {ax['label']}")
    st.caption(f"- `theta` — {theta['meaning']}; {theta['status']} "
               f"(range {theta['range'][0]}–{theta['range'][1]}). {theta['registry_ref']}")
with col_y:
    st.markdown("**NOT COMPUTED (stated absences — by design)**")
    for item in d["not_computed"]:
        st.caption(f"- {item}")

with st.expander("What this scenario must NOT be used to say"):
    for item in d["do_not_say"]:
        st.markdown(f"- {item}")

# ─── 6 · Registration footer ────────────────────────────────────────────────
st.divider()
r = reg[reg.scenario_id == d["scenario_id"]].iloc[0]
st.caption(
    f"Registered: `{r.definition_file}` · sha256 `{str(r.definition_sha256)[:12]}` · "
    f"created by {r.created_by} on {d['created_utc']} · registered {r.registered_utc}. "
    f"Promotion path: {d['promotion_path']}")
