"""Quarterly allocation — the governance committee's flow (process rehearsal).

Implements Screens 1, 3 and 5 of docs/FLOW_QUARTERLY_ALLOCATION.md on one page
and links to the existing pages that serve Screens 0, 2 and 4. Screen 6 is a
CLI step and is described, not built. This is a rehearsal of the decision
process — not a funding recommendation. Read-only; every figure carries one of
four labels: SOURCE-BACKED / SYNTHETIC / ASSUMPTION / NOT COMPUTED.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ROOT_STR = str(ROOT)
if ROOT_STR in sys.path:
    sys.path.remove(ROOT_STR)
sys.path.insert(0, ROOT_STR)

from financial_layer.model import (  # noqa: E402
    employment_portfolio_metrics,
    load_employment_spine,
    package_employment_table,
)


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode.

    Links resolve normally when the app runs through streamlit_app.py; in a
    bare test run the navigation table does not exist, so we skip quietly.
    """
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} — open from the app's navigation menu.")

st.title(":material/gavel: Quarterly allocation — committee rehearsal")
st.caption(
    "A rehearsal of the decision *process*, not a funding recommendation. The "
    "decision object is now anchored on one outcome — paid work 12 months after "
    "support entry — with a synthetic baseline/endline cohort and a synthetic "
    "project-linked cost ledger standing in for the real ones. Every cost and "
    "effect is labelled; none is a causal estimate."
)

with st.expander("How to read the labels on this page"):
    st.markdown(
        "| Label | Meaning |\n|---|---|\n"
        "| **SOURCE-BACKED** | computed from the verified corpus / hypergraph "
        "| KPI records; provenance shown |\n"
        "| **SYNTHETIC** | rehearsal value from files tagged `synthetic_demo`; "
        "ranges, never points |\n"
        "| **ASSUMPTION** | owner- or committee-set; lives in the versioned "
        "registry or in this spec |\n"
        "| **NOT COMPUTED** | the honest gap; names the data or engine that "
        "would compute it |\n\n"
        "Prices are COP. No probability is assigned to any scenario in this "
        "flow. The app never writes: the commitment record (Screen 6) is "
        "produced by a CLI step."
    )

# ─── Flow map: which screens live where ─────────────────────────────────────
st.markdown(
    "**The flow:** S0 evidence brief → S1 decision object → S2 options → "
    "S3 what must be true → S4 stress test → S5 what we would learn → "
    "S6 commitment record."
)
c1, c2, c3 = st.columns(3, gap="small")
with c1:
    _page_link(
        "app_pages/thematic_map.py",
        label="S0 · Evidence brief (thematic map)",
        icon=":material/description:",
    )
with c2:
    _page_link(
        "app_pages/financial_layer.py",
        label="S2 & S4 · Options and stress test",
        icon=":material/account_balance:",
    )
with c3:
    _page_link(
        "app_pages/employment_outcome.py",
        label="S0 · Outcome status",
        icon=":material/monitoring:",
    )

# ─── Screen 1 · The decision object ─────────────────────────────────────────
st.subheader("Screen 1 · The decision object")
st.markdown(
    "*What decision are we actually making?* The committee fixes the object "
    "before discussing options. The **without-support (BAU) alternative is "
    "mandatory** — it cannot be deselected (PlusValue lesson; enforced by the "
    "Costs & packages page)."
)

_decision = json.loads(
    (ROOT / "windtunnel" / "contracts" / "example_decision_input.json")
    .read_text(encoding="utf-8")
)
_budget = _decision["budget"]["total_cop"]
_objectives = "; ".join(
    f"{o['statement']} [{o['role']}]" for o in _decision["objectives"]
)
_constraints = _decision["constraints"]

_spine = load_employment_spine()
_cohort = _spine["cohort"]
_supported_n = int(_cohort["arm"].eq("supported").sum())
_comparison_n = int(_cohort["arm"].eq("comparison").sum())
_followup_rate = float(_cohort["followup_completed"].mean())
_ledger = _spine["ledger"]
_grant = float(_ledger.loc[_ledger["cost_type"].eq("grant"), "amount_cop"].sum())
_investment = float(
    _ledger.loc[_ledger["cost_type"].eq("investment"), "amount_cop"].sum()
)
_unrecovered = float(
    (
        _ledger.loc[_ledger["cost_type"].eq("investment"), "amount_cop"]
        - _ledger.loc[_ledger["cost_type"].eq("investment"), "repayment_amount_cop"]
    ).clip(lower=0).sum()
)
_effect_base = _spine["effects"][
    _spine["effects"]["case"].eq("base") & ~_spine["effects"]["package_id"].eq("M1")
]
_effect_low = _spine["effects"][
    _spine["effects"]["case"].eq("low") & ~_spine["effects"]["package_id"].eq("M1")
]
_effect_high = _spine["effects"][
    _spine["effects"]["case"].eq("high") & ~_spine["effects"]["package_id"].eq("M1")
]
_selected_metrics = employment_portfolio_metrics(
    _spine,
    [
        p["package_id"]
        for p in _decision["portfolio"]
        if p["intervention_type"] == "fund_package"
    ],
)

_contract_rows = [
    {
        "Field": "primary_outcome",
        "Example value": (
            f"{_decision['primary_outcome']['outcome_id']} · "
            f"{_decision['primary_outcome']['horizon_months']} months · "
            f"{_decision['primary_outcome']['unit']}"
        ),
        "Who sets it": "programme office",
        "Label": "SYNTHETIC",
        "Note": "working definition; the instrument and verification protocol are not yet fielded",
    },
    {
        "Field": "budget.total_cop",
        "Example value": f"{_budget:,.0f} COP",
        "Who sets it": "programme office",
        "Label": "ASSUMPTION",
        "Note": "illustrative anchor from the design document — not a budget fact",
    },
    {
        "Field": "objectives (3, disaggregated)",
        "Example value": _objectives,
        "Who sets it": "programme office",
        "Label": "ASSUMPTION",
        "Note": "the 12-month paid-work outcome is primary; the others stay separate and are never collapsed into one score",
    },
    {
        "Field": "cohort",
        "Example value": (
            f"{len(_cohort)} people ({_supported_n} supported / "
            f"{_comparison_n} comparison); {_followup_rate:.1%} followed up"
        ),
        "Who sets it": "programme office",
        "Label": "SYNTHETIC",
        "Note": "person-level baseline/endline stand-in; replace with one real cohort",
    },
    {
        "Field": "cost_ledger",
        "Example value": (
            f"grant COP {_grant / 1_000_000:,.1f}M · investment principal "
            f"COP {_investment / 1_000_000:,.1f}M (unrecovered "
            f"{_unrecovered / 1_000_000:,.1f}M)"
        ),
        "Who sets it": "finance office",
        "Label": "SYNTHETIC",
        "Note": "grant lines reconcile exactly to packages.cost_base_cop; investment principal is kept separate",
    },
    {
        "Field": "effect_assumptions",
        "Example value": (
            f"base {_effect_base['effect_pp'].min():+.1f} to "
            f"{_effect_base['effect_pp'].max():+.1f} pp; low "
            f"{_effect_low['effect_pp'].min():+.1f} to "
            f"{_effect_low['effect_pp'].max():+.1f}; high "
            f"{_effect_high['effect_pp'].min():+.1f} to "
            f"{_effect_high['effect_pp'].max():+.1f}"
        ),
        "Who sets it": "analysis",
        "Label": "SYNTHETIC",
        "Note": "cohort contrast, not a causal effect; low/high are stress cases",
    },
    {
        "Field": "scope.zones",
        "Example value": " / ".join(_decision["scope"]["zones"]),
        "Who sets it": "programme office",
        "Label": "ASSUMPTION",
        "Note": "package delivery zones; not a municipal sampling frame",
    },
    {
        "Field": "scope.networks",
        "Example value": ", ".join(_decision["scope"]["networks"]),
        "Who sets it": "programme office",
        "Label": "SOURCE-BACKED",
        "Note": "all four exist as network nodes in the hypergraph",
    },
    {
        "Field": "portfolio (package funding)",
        "Example value": "; ".join(
            f"{p.get('package_id', p['intervention_type'])} "
            f"({p['cost_cop']:,.0f} COP)"
            for p in _decision["portfolio"]
        ),
        "Who sets it": "committee draft",
        "Label": "SYNTHETIC",
        "Note": (
            f"selected set: {_selected_metrics['incremental_transitions']:.1f} "
            f"modeled incremental transitions at "
            f"COP {_selected_metrics['net_resource_cost_cop'] / 1_000_000:,.1f}M net resource cost"
        ),
    },
    {
        "Field": "constraints",
        "Example value": (
            f"min zone coverage {_constraints['min_zone_coverage']} · "
            f"max concentration HHI {_constraints['max_concentration_hhi']} · "
            f"risk posture {_constraints['risk_posture']}"
        ),
        "Who sets it": "committee",
        "Label": "ASSUMPTION",
        "Note": "the committee's own guardrails, editable per quarter",
    },
    {
        "Field": "horizon_quarters",
        "Example value": f"{_decision['horizon_quarters']}",
        "Who sets it": "committee",
        "Label": "ASSUMPTION",
        "Note": "",
    },
    {
        "Field": "without-support (BAU) alternative",
        "Example value": "mandatory, cannot be deselected",
        "Who sets it": "project rule",
        "Label": "SOURCE-BACKED",
        "Note": "enforced in the Costs & packages page",
    },
]
st.dataframe(pd.DataFrame(_contract_rows), width="stretch", hide_index=True)
st.caption(
    "The spine is inspectable: `windtunnel/contracts/example_decision_input.json` "
    "requires the primary outcome, cohort, cost ledger and effect assumptions. "
    f"The cohort has {len(_cohort):,} synthetic people; the ledger's grant lines "
    f"sum to COP {_grant / 1_000_000:,.1f}M and reconcile to the package base "
    "costs. For context on the concentration cap: coordination concentration "
    "measured today (SOURCE-BACKED, neural audit) — Cartagena HHI 1.0 (single "
    "coordinator), Necoclí 0.42. The cap above applies to *capital* in the "
    "contract; the coordination figures are a related territorial signal, not "
    "a finding about money."
)

# ─── Screen 3 · What must be true ───────────────────────────────────────────
st.subheader("Screen 3 · What has to be true")
st.markdown(
    "*What has to be true for each option to work — and do we believe it?* "
    "Pick the packages an option would contain; the table shows which causal "
    "arrows the option's effect story rests on and whether the corpus "
    "actually supports each one."
)

_pkgs = pd.read_csv(ROOT / "financial_layer" / "data" / "packages.csv")
_warrant = pd.read_csv(ROOT / "windtunnel" / "data" / "skeleton_warrant.csv")
_verdicts = {
    str(r.object_id): (str(r.verdict), int(r.n_support), int(r.n_contradict))
    for r in _warrant.itertuples()
}

# Human descriptions for the skeleton objects (from the skeleton file itself).
_OBJ_DESC = {
    "L1": "women's participation → zone trust",
    "L2": "zone trust → women's participation",
    "L3": "reporting burden → organisation capacity (negative)",
    "L4": "prototype births → zone trust",
    "L5": "documented records → reporting burden",
    "R1": "the growth loop: trust × participation tipping engine",
    "R2": "prototypes → visible success → trust → participation",
    "R3": "what gets recorded gets funded gets recorded",
    "B1_paperwork_trap": "the paperwork trap: reporting strangles delivery "
                         "while dashboards stay green",
    "M_demonstration": "seeing peers succeed",
    "M_fatigue": "meeting fatigue",
    "M_trust_presence": "trust via repeated presence",
    "candidate:gender_constraints_participation":
        "staged candidate: gender constraints gate participation "
        "(evidence in corpus, not yet an accepted skeleton arrow)",
}

# Owner-set mapping package → arrows it relies on. Labelled ASSUMPTION in the
# spec: the committee must review this mapping, not inherit it silently.
_PKG_ASSUMES = {
    "A1": (["L1", "L2", "R1"],
           "women-led circles assume participation and trust reinforce each "
           "other"),
    "A2": (["candidate:gender_constraints_participation", "L2"],
           "removes care/transport barriers; assumes gender constraints gate "
           "trust → participation"),
    "A3": (["L4", "R2"],
           "clinic assumes prototypes become visible successes that build "
           "zone trust"),
    "A4": (["L4", "R2"],
           "tourism route assumes visible prototypes build zone trust"),
    "A5": (["L4", "R2"],
           "youth lab assumes prototype visibility builds trust"),
    "A6": (["R2", "M_demonstration"],
           "market linkage assumes visible success demonstrates viability to "
           "peers"),
    "A7": (["L2", "M_trust_presence"],
           "outreach assumes repeated presence builds trust before products "
           "matter"),
    "M1": (["L5", "R3", "B1_paperwork_trap"],
           "follow-up measurement buys the funding link (R3) but adds "
           "documented records and reporting burden (L5, B1)"),
}

_default = ["A1", "M1"]
_selection = st.multiselect(
    "Packages in this candidate option",
    options=list(_pkgs["package_id"]),
    default=_default,
    format_func=lambda pid: (
        f"{pid} — {_pkgs.loc[_pkgs.package_id == pid, 'package_name'].iloc[0]}"
    ),
)

_rows, _relied = [], []
if _selection:
    _employment_table = package_employment_table(_spine)
    _employment_table = _employment_table[
        _employment_table["package_id"].isin(_selection)
    ].copy()
    _option_metrics = employment_portfolio_metrics(_spine, _selection)

    st.markdown("#### Employment effect and cost of this option")
    st.caption(
        "Read this before the mechanism arrows. The effect is a synthetic "
        "supported-minus-comparison contrast in the 12-month cohort; the "
        "comparison is not randomised, so it is not a causal effect. The "
        "cost-per-transition column divides net resource cost by modeled "
        "incremental transitions and is undefined when the effect is zero."
    )
    _option_cols = st.columns(4)
    _option_cols[0].metric(
        "Supported people in the option",
        f"{_option_metrics['n_supported']:,}",
        "synthetic cohort",
    )
    _option_cols[1].metric(
        "Modeled incremental transitions (base)",
        f"{_option_metrics['incremental_transitions']:.1f}",
        "not a forecast",
    )
    _option_cols[2].metric(
        "Grant cash",
        f"COP {_option_metrics['grant_cop'] / 1_000_000:,.1f}M",
        "funder cost",
    )
    _option_cols[3].metric(
        "Cost per modeled transition",
        (
            f"COP {_option_metrics['cost_per_transition_cop'] / 1_000_000:,.1f}M"
            if _option_metrics["incremental_transitions"] > 0
            else "undefined — zero effect"
        ),
        "net resource cost / transition",
    )

    _employment_view = pd.DataFrame([
        {
            "Package": row.package_id,
            "Assigned": row.n_assigned,
            "Follow-up": f"{row.n_followup} ({row.followup_completion:.0%})",
            "12-month rate": (
                f"{row.transition_rate:.1%}" if pd.notna(row.transition_rate) else "—"
            ),
            "Wilson 95%": (
                f"{row.wilson_low:.1%}–{row.wilson_high:.1%}"
                if pd.notna(row.wilson_low) else "—"
            ),
            "Effect vs comparison": (
                f"{row.effect_pp_base:+.1f} pp "
                f"(95% {row.effect_ci_low:+.1f} to {row.effect_ci_high:+.1f})"
                if row.package_id != "M1" else "measurement only"
            ),
            "Grant (COP M)": row.grant_cop / 1_000_000,
            "Net resource (COP M)": row.net_resource_cost_cop / 1_000_000,
            "Cost per modeled transition (COP M)": (
                row.cost_per_transition_cop / 1_000_000
                if pd.notna(row.cost_per_transition_cop) else None
            ),
        }
        for row in _employment_table.itertuples(index=False)
    ])
    st.dataframe(
        _employment_view,
        width="stretch",
        hide_index=True,
        column_config={
            "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
            "Net resource (COP M)": st.column_config.NumberColumn(format="%.1f"),
            "Cost per modeled transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    st.caption(
        "M1 is follow-up measurement: it buys evidence, not transitions, so its "
        "effect is zero by assumption. The synthetic ledger carries "
        f"COP {_investment / 1_000_000:,.1f}M of partner investment principal "
        f"separately from COP {_grant / 1_000_000:,.1f}M of grants; net resource "
        f"cost adds only the unrecovered COP {_unrecovered / 1_000_000:,.1f}M."
    )


    for pid in _selection:
        objects, why = _PKG_ASSUMES.get(pid, ([], "owner must define this "
                                                 "package's assumptions"))
        _relied.extend(objects)
        mix = ", ".join(
            f"{o} ({_verdicts.get(o, ('?',))[0]})" for o in objects
        ) or "—"
        _rows.append({
            "Package": pid,
            "Zone(s)": _pkgs.loc[_pkgs.package_id == pid, "zones"].iloc[0],
            "Assumes these arrows": "; ".join(
                f"{o} — {_OBJ_DESC.get(o, o)}" for o in objects
            ) or "unmapped — owner must define",
            "Warrant verdict": mix,
            "Why this mapping": why,
        })
    st.dataframe(pd.DataFrame(_rows), width="stretch", hide_index=True)

    _floating = [o for o in set(_relied)
                 if _verdicts.get(o, ("floating",))[0] == "floating"]
    _staged = [o for o in set(_relied)
               if str(o).startswith("candidate:")]
    _corroborated = [o for o in set(_relied)
                     if _verdicts.get(o, ("",))[0] == "corroborated"]
    _partial = [o for o in set(_relied)
                if _verdicts.get(o, ("",))[0] == "partial"]

    if _floating:
        st.warning(
            f"**{_floating.__len__()} of {len(set(_relied))} arrows this "
            f"option rests on are floating — no qualifying corpus support "
            f"under the A-05 rule:** "
            + "; ".join(f"{o} ({_OBJ_DESC.get(o, o)})" for o in sorted(_floating))
            + ". The option's effect story cannot be grounded in the records "
              "today. Fund it only with the measurement options in Screen 5 "
              "attached.",
            icon=":material/warning:",
        )
    else:
        st.success(
            "No floating arrows in this selection — but nothing here is a "
            "forecast: corroborated means documentary support exists, not "
            "that the effect size is known.",
            icon=":material/verified:",
        )
    st.caption(
        f"Verdict mix for this option: {len(_corroborated)} corroborated · "
        f"{len(_partial)} partial · {len(_floating)} floating · "
        f"{len(_staged)} staged candidates. "
        "One honest detail: L1 (participation → trust) is labelled "
        "'testimony' in the skeleton file yet has zero qualifying claims "
        "under A-05 — the label and the evidence disagree, and the verdict "
        "follows the evidence. The option→arrow mapping itself is an "
        "ASSUMPTION: the committee must review it, not inherit it."
    )
else:
    st.info("Select at least one package to see what the option assumes.")

# ─── Screen 5 · What we would learn ─────────────────────────────────────────
st.subheader("Screen 5 · What we would learn")
st.markdown(
    "*If we fund this, what should we watch?* Every open question below is "
    "drawn from the warrant and data-issue registers (SOURCE-BACKED). The "
    "costs are owner-set placeholders. These are **measurement options with "
    "named costs — explicitly not a value-of-information calculation** (no "
    "VOI engine exists)."
)

_learn = pd.DataFrame([
    {
        "Open question": "What is the real 12-month paid-work transition for "
                         "one cohort? (primary outcome)",
        "Why it matters": "the decision object's primary objective; the "
                          "synthetic cohort is a placeholder",
        "Cheapest observation": "baseline + 12-month follow-up for one intake "
                                "round; retain privacy-safe person IDs and record "
                                "missing status separately",
        "Test cost": "M1 package COP 9.0M (synthetic placeholder)",
        "Who bears it": "partners + cohort — done with, not on",
    },
    {
        "Open question": "Do women's participation gains actually build zone "
                         "trust? (L1 — floating)",
        "Why it matters": "every A1-style option and the R1 growth loop",
        "Cheapest observation": "re-code the 65 perception records against "
                                "the A-05 verb rule, then ask the "
                                "perceptions owners directly",
        "Test cost": "desk work — no new cost",
        "Who bears it": "analysts",
    },
    {
        "Open question": "Does reporting burden crowd out delivery? "
                         "(L3 / L5 / B1 — all floating, one free parameter)",
        "Why it matters": "the M1 measurement package and every scale-up "
                          "story",
        "Cheapest observation": "add one reporting-hours field to an existing "
                                "form for one quarter",
        "Test cost": "staff time — owner-set",
        "Who bears it": "field team",
    },
    {
        "Open question": "Does the trust × participation loop cross its "
                         "tipping threshold? (R1 — floating)",
        "Why it matters": "every 'self-sustaining ecosystem' claim the "
                          "programme may want to make",
        "Cheapest observation": "a pre/post trust question in one zone — "
                                "designed and paid with the community, not "
                                "extracted from it",
        "Test cost": "~9M COP (design-doc example, owner-set)",
        "Who bears it": "community — must be compensated",
    },
    {
        "Open question": "Can the synthetic ledger be replaced by one quarter "
                         "of actual disbursements?",
        "Why it matters": "cost per modeled transition for real; the synthetic "
                          "ledger only demonstrates the schema",
        "Cheapest observation": "finance office extracts actual grant and "
                                "investment lines for one quarter, one zone, "
                                "with source documents",
        "Test cost": "staff time — owner-set",
        "Who bears it": "finance team",
    },
    {
        "Open question": "Can the same cohort be followed beyond 12 months, "
                         "and at acceptable attrition?",
        "Why it matters": "the programme outcome definition and every "
                          "quality/retention claim",
        "Cheapest observation": "pilot the baseline/endline protocol on one "
                                "existing cohort; report completeness before "
                                "scaling",
        "Test cost": "owner-set",
        "Who bears it": "partners + cohort — done with, not on",
    },
])
st.dataframe(_learn, width="stretch", hide_index=True)
st.caption(
    "Ethics rule from the project guardrails: every measurement option names "
    "who bears the cost, and community-borne tests are done *with* the "
    "community, not *on* it."
)

# ─── Screen 6 · The commitment record (described, not built) ────────────────
with st.expander("Screen 6 · The commitment record (CLI step — not in the app)"):
    st.markdown(
        "When the committee decides, the decision is frozen as a JSON object "
        "validated against `windtunnel/contracts/decision_output.schema.json`, "
        "containing:\n\n"
        "- option chosen and tranche schedule;\n"
        "- stage-gate conditions (which observation unlocks which tranche);\n"
        "- the assumption versions relied on — registry version + hash;\n"
        "- **which inputs were synthetic** (restated, not forgotten);\n"
        "- recorded dissent;\n"
        "- the observation plan from Screen 5;\n"
        "- the review date.\n\n"
        "The app is read-only and never writes; the record is produced by a "
        "CLI step, so the commitment outlives the meeting."
    )
