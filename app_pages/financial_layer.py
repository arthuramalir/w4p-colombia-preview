#!/usr/bin/env python
"""Employment-first cost and portfolio view.

The decision criterion is the 12-month paid-work transition, not a preference
index over operational proxies. Costs come from the project-linked synthetic
ledger; effects come from the synthetic baseline/endline cohort. Both are
replaceable files, and neither is a causal estimate or a funding recommendation.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ROOT_STR = str(ROOT)
if ROOT_STR in sys.path:
    sys.path.remove(ROOT_STR)
sys.path.insert(0, ROOT_STR)

from financial_layer.model import (  # noqa: E402
    aggregate_consequences,
    demo_preference_index,
    employment_portfolio_metrics,
    enumerate_employment_portfolios,
    load_data,
    load_employment_spine,
    package_cost_components,
    package_employment_table,
    selected_consequences,
)

COP_M = 1_000_000


def _millions(value: float | int) -> float:
    return float(value) / COP_M


def _fmt_money(value: float | int) -> str:
    return f"COP {_millions(value):,.1f}M"


def _fmt_rate(value: float) -> str:
    return "—" if pd.isna(value) else f"{value:.1%}"


def _fmt_pp(value: float) -> str:
    return "—" if pd.isna(value) else f"{value:+.1f} pp"


spine = load_employment_spine()
packages = spine["packages"].copy()
cohort = spine["cohort"]
ledger = spine["ledger"]
definition = spine["definition"].iloc[0]

public_view = globals().get("PUBLIC_VIEW")
if not public_view:
    st.title(":material/account_balance: Financial layer — employment first")
    st.page_link("app_pages/integrated_allocation.py", label="Run the integrated Bayesian portfolio allocation", icon=":material/account_balance_wallet:")
    st.page_link("app_pages/bayesian_portfolio.py", label="Explore the Bayesian portfolio research workbench", icon=":material/model_training:")
    st.caption("The Bayesian workbench is a separate assumption-based package comparison; it does not update this synthetic cohort or ledger.")
    st.caption(
        "The primary decision criterion is paid work 12 months after support entry. "
        "This page compares package cohorts on their synthetic transition contrast and "
        "their project-linked cost ledger. It does not forecast impact, calculate ROI, "
        "or recommend a portfolio."
    )
    st.warning(
        "Synthetic demonstration only. The cohort, cost ledger and effect table are "
        "replaceable stand-ins tagged synthetic. The comparison group is not randomised, "
        "so every effect shown is a scenario contrast, not a causal effect. No probability "
        "is assigned to any case.",
        icon=":material/science:",
    )



package_labels = {
    row.package_id: f"{row.package_id} — {row.package_name}"
    for row in packages.itertuples()
}

control_cols = st.columns(4)
with control_cols[0]:
    budget_m = st.slider("Grant ceiling (million COP)", 10, 100, 45, 5, key="fin_budget", persist_state="session")
with control_cols[1]:
    cost_case = st.selectbox("Package cost case", ["Low", "Base", "High"], index=1, key="fin_cost", persist_state="session")
with control_cols[2]:
    effect_case = st.selectbox(
        "Outcome assumption",
        ["Low", "Base", "High"],
        index=1,
        key="fin_effect", persist_state="session",
        help="The package table and portfolio rankings always show all three cases.",
    )
with control_cols[3]:
    min_zones = st.slider("Minimum delivery zones", 0, 3, 0, 1, key="fin_zones", persist_state="session")

default_ids = [package_id for package_id in ("A1", "A3", "M1") if package_id in package_labels]
selected_labels = st.multiselect(
    "Package set to inspect",
    options=list(package_labels.values()), key="fin_packages", persist_state="session",
    default=[package_labels[package_id] for package_id in default_ids],
    help="Leave empty to inspect the no-new-package alternative (BAU).",
)
selected_ids = [label.split(" — ", 1)[0] for label in selected_labels]
budget_cop = int(budget_m * COP_M)
selected_metrics = employment_portfolio_metrics(
    spine, selected_ids, effect_case.lower(), cost_case.lower()
)

metric_cols = st.columns(5)
metric_cols[0].metric(
    "Supported people",
    f"{selected_metrics['n_supported']:,}",
    help="synthetic cohort",
)
metric_cols[1].metric(
    "Additional people in work",
    f"{selected_metrics['incremental_transitions']:.1f}",
    help=f"{effect_case.lower()} case",
)
metric_cols[2].metric(
    "Grant cash",
    _fmt_money(selected_metrics["grant_cop"]),
    help="funder budget line",
)
metric_cols[3].metric(
    "Net resource cost",
    _fmt_money(selected_metrics["net_resource_cost_cop"]),
    help="grant + unrecovered principal",
)
metric_cols[4].metric(
    "Cost per modeled transition",
    (
        _fmt_money(selected_metrics["cost_per_transition_cop"])
        if selected_metrics["incremental_transitions"] > 0
        else "undefined — zero effect"
    ),
    help="not cost-effectiveness",
)

if selected_metrics["grant_cop"] > budget_cop:
    st.error("This package set exceeds the selected synthetic grant budget.")
elif not selected_ids:
    st.info(
        "BAU / no new package: zero additional package grant and zero modeled "
        "incremental transitions in this comparison. Existing activity and "
        "outcomes are not measured or set to zero."
    )
elif not any(selected_ids):
    st.info("Select at least one package to inspect its employment contrast.")

if not public_view:
    tabs = st.tabs(["Employment outcome", "Portfolio ranking", "Cost ledger", "Definitions & limits"])


def render_interventions():
    comparison = package_employment_table(spine)
    display = pd.DataFrame([
        {
            "ID": row.package_id,
            "Synthetic package": row.package_name,
            "Assigned": row.n_assigned,
            "Follow-up": row.followup_completion,
            "12-month rate": row.transition_rate,
            "Wilson 95%": (
                f"{row.wilson_low:.1%}–{row.wilson_high:.1%}"
                if pd.notna(row.wilson_low) else "—"
            ),
            "Comparison rate": row.comparison_rate,
            "Effect base (pp)": row.effect_pp_base,
            "Effect low / high (pp)": f"{row.effect_pp_low:+.1f} / {row.effect_pp_high:+.1f}",
            "Effect 95% interval (pp)": (
                f"{row.effect_ci_low:+.1f} to {row.effect_ci_high:+.1f}"
                if pd.notna(row.effect_ci_low) else "—"
            ),
            "Grant (COP M)": _millions(row.grant_cop),
            "Net resource (COP M)": _millions(row.net_resource_cost_cop),
            "Cost per modeled transition (COP M)": (
                _millions(row.cost_per_transition_cop)
                if pd.notna(row.cost_per_transition_cop) else None
            ),
            "Causal status": row.causal_status,
        }
        for row in comparison.itertuples(index=False)
    ])
    st.subheader("Package cohorts on the primary outcome")
    st.caption(
        "The rate is paid work at 12 months among completed follow-ups. Wilson "
        "bounds describe sampling-style uncertainty in the synthetic cohort, not "
        "a causal interval. M1 is measurement only; its effect is zero by assumption."
    )
    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config={
            "Follow-up": st.column_config.NumberColumn(format="percent"),
            "12-month rate": st.column_config.NumberColumn(format="percent"),
            "Comparison rate": st.column_config.NumberColumn(format="percent"),
            "Effect base (pp)": st.column_config.NumberColumn(format="%+.1f"),
            "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
            "Net resource (COP M)": st.column_config.NumberColumn(format="%.1f"),
            "Cost per modeled transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    chart = comparison[~comparison["package_id"].eq("M1")].copy()
    chart["label"] = chart["package_id"] + " · " + chart["package_name"]
    figure = go.Figure(go.Bar(
        x=chart["label"],
        y=chart["transition_rate"],
        marker_color="#396c72",
        error_y={
            "type": "data",
            "symmetric": False,
            "array": chart["wilson_high"] - chart["transition_rate"],
            "arrayminus": chart["transition_rate"] - chart["wilson_low"],
        },
        text=[_fmt_rate(value) for value in chart["transition_rate"]],
        textposition="outside",
        hovertemplate="%{x}<br>%{y:.1%} in paid work at 12 months<extra></extra>",
    ))
    comparison_rate = float(comparison["comparison_rate"].dropna().iloc[0])
    figure.add_hline(
        y=comparison_rate,
        line_dash="dash",
        line_color="#8b6aa8",
        annotation_text=f"comparison {comparison_rate:.1%}",
        annotation_position="top left",
    )
    figure.update_layout(
        title="Synthetic 12-month paid-work transition by package cohort",
        yaxis_title="Rate among completed follow-ups",
        yaxis=dict(tickformat=".0%", range=[0, 0.75]),
        xaxis_title="",
        height=420,
        margin=dict(l=20, r=20, t=70, b=110),
        showlegend=False,
    )
    st.plotly_chart(figure, width="stretch")

    st.subheader("Effect assumptions are stress cases, not confidence intervals")
    effect_chart = comparison[~comparison["package_id"].eq("M1")].copy()
    effect_chart["label"] = effect_chart["package_id"] + " · " + effect_chart["package_name"]
    effect_figure = go.Figure()
    effect_figure.add_trace(go.Scatter(
        x=effect_chart["effect_pp_base"],
        y=effect_chart["label"],
        mode="markers",
        marker=dict(size=11, color="#396c72"),
        error_x=dict(
            type="data",
            symmetric=False,
            array=effect_chart["effect_pp_high"] - effect_chart["effect_pp_base"],
            arrayminus=effect_chart["effect_pp_base"] - effect_chart["effect_pp_low"],
            thickness=2,
            width=7,
        ),
        customdata=effect_chart[["effect_ci_low", "effect_ci_high"]],
        hovertemplate=(
            "%{y}<br>Base %{x:+.1f} pp"
            "<br>Newcombe 95% %{customdata[0]:+.1f} to %{customdata[1]:+.1f}"
            "<extra></extra>"
        ),
    ))
    effect_figure.add_vline(x=0, line_dash="dash", line_color="#6f7777")
    effect_figure.update_layout(
        title="Supported minus comparison (percentage points)",
        xaxis_title="Effect (pp)",
        yaxis_title="",
        height=380,
        margin=dict(l=20, r=20, t=60, b=50),
        showlegend=False,
    )
    st.plotly_chart(effect_figure, width="stretch")
    st.caption(
        "The point is the base cohort contrast; the whisker is the low/high stress "
        "range. Both can include zero. A positive value means the package cohort "
        "had a higher modeled transition rate than the comparison cohort, not that "
        "the package caused it."
    )

    st.subheader("Selected set")
    if selected_ids:
        selected_view = comparison[comparison["package_id"].isin(selected_ids)][[
            "package_id", "package_name", "n_assigned", "n_followup",
            "transition_rate", "effect_pp_base", "incremental_transitions",
            "grant_cop", "net_resource_cost_cop", "cost_per_transition_cop",
        ]].copy()
        selected_view["transition_rate"] = selected_view["transition_rate"].map(_fmt_rate)
        selected_view["effect_pp_base"] = selected_view["effect_pp_base"].map(_fmt_pp)
        selected_view["grant_cop"] = selected_view["grant_cop"].map(_fmt_money)
        selected_view["net_resource_cost_cop"] = selected_view["net_resource_cost_cop"].map(_fmt_money)
        selected_view["cost_per_transition_cop"] = selected_view[
            "cost_per_transition_cop"
        ].map(lambda value: _fmt_money(value) if pd.notna(value) else "undefined")
        st.dataframe(selected_view, width="stretch", hide_index=True)
        st.caption(
            "Incremental transitions apply the follow-up contrast to all assigned "
            "supported people, assuming people with missing follow-up have the same "
            "contrast. That is a modeling assumption, not an observed count. Package "
            "effects are added under a synthetic non-overlap assumption; a real "
            "portfolio needs person-level IDs and de-duplication across packages."
        )
    else:
        st.info("No package selected: the BAU alternative has no modeled incremental transitions.")


if not public_view or public_view == "Interventions":
    with st.container() if public_view else tabs[0]:
        render_interventions()


@st.cache_data(max_entries=8, show_spinner="Comparing package combinations…",
               hash_funcs={pd.DataFrame: lambda table: table.to_json(orient="split", double_precision=15)})
def portfolio_universe(inputs, cost):
    # The grant ceiling and zone requirement only exclude combinations.
    # Enumerate once for the maximum slider value and reuse the exact same rows.
    return enumerate_employment_portfolios(inputs, 100 * COP_M, cost, 0)


def render_allocation():
    from financial_layer.robust import compare_robust_portfolios, load_robust_scenarios

    st.subheader("Robust decisions under competing assumptions")
    st.caption(
        "Synthetic assumptions, without scenario probabilities. Objective: maximize modeled "
        "additional paid-work transitions at 12 months. Regret is the gap to the best "
        "feasible portfolio in the same scenario; minimax minimizes the largest gap."
    )
    scenario_inputs = load_robust_scenarios()
    scenario_names = scenario_inputs.drop_duplicates("scenario_id").set_index("scenario_id")["scenario_name"].to_dict()
    active_scenarios = st.multiselect(
        "Scenarios to compare", list(scenario_names), default=list(scenario_names),
        format_func=lambda key: scenario_names[key], key="robust_scenario_selection", persist_state="session",
    )
    st.caption(
        "This comparison uses each scenario's own cost and effect inputs, independently of "
        "the headline cost/effect selectors. Candidates must meet the grant budget in every "
        "selected scenario. The scenario benchmark can choose any portfolio feasible in that "
        "scenario. BAU is retained even when minimum new-delivery coverage is requested; "
        "its zero denotes additional outcomes only. Existing BAU outcomes and costs are unknown."
    )
    if not active_scenarios:
        st.info("Select at least one scenario to compare portfolios.")
    else:
        active_inputs = scenario_inputs[scenario_inputs.scenario_id.isin(active_scenarios)]
        robust_ranking, robust_audit = compare_robust_portfolios(
            spine, active_inputs, budget_cop, min_zones
        )
        winner = robust_ranking.iloc[0]
        maximin = robust_ranking.sort_values(
            ["worst_transitions", "max_grant_cop", "portfolio"], ascending=[False, True, True]
        ).iloc[0]
        st.markdown(f"**Smallest worst regret:** {winner['portfolio']}")
        st.caption(
            f"Worst regret: {winner['worst_regret']:.2f} modeled transitions. "
            f"{int(robust_ranking.minimax_tie.sum())} portfolio(s) tie on this criterion; "
            "display order breaks ties by lower maximum grant cash, then portfolio name. "
            f"Highest worst-case outcome: {maximin['portfolio']} "
            f"({maximin['worst_transitions']:.2f} modeled transitions)."
        )
        st.dataframe(
            robust_ranking.rename(columns={
                "package_ids": "Package IDs", "portfolio": "Portfolio",
                "worst_regret": "Worst regret (modeled transitions)",
                "worst_transitions": "Worst modeled transitions",
                "best_transitions": "Best modeled transitions",
                "max_grant_cop": "Maximum grant (COP)", "minimax_tie": "Ties for minimum regret",
            }), hide_index=True, width="stretch", alt="Portfolios ranked by worst scenario regret",
        )
        inspect_id = st.selectbox(
            "Inspect portfolio across scenarios", robust_ranking.package_ids.tolist(),
            format_func=lambda value: value.replace(";", " + ") or "BAU / no new package",
        )
        inspected = robust_audit[robust_audit.package_ids.eq(inspect_id)]
        st.dataframe(
            inspected[["scenario_id", "transitions", "scenario_best_transitions", "regret", "grant_cop"]].rename(columns={
                "scenario_id": "Scenario", "transitions": "Modeled transitions",
                "scenario_best_transitions": "Best feasible modeled transitions",
                "regret": "Regret (modeled transitions)", "grant_cop": "Grant (COP)",
            }),
            hide_index=True, width="stretch", alt="Selected portfolio outcomes and regret by scenario",
        )
        leaders = robust_audit[robust_audit.feasible].sort_values(
            ["scenario_id", "transitions", "grant_cop", "portfolio"],
            ascending=[True, False, True, True],
        ).drop_duplicates("scenario_id")
        st.markdown("**Which assumptions change the scenario's preferred portfolio?**")
        st.dataframe(leaders[["scenario_id", "portfolio", "transitions", "grant_cop", "robust_feasible"]].rename(columns={
            "scenario_id": "Scenario", "portfolio": "Scenario leader", "transitions": "Modeled transitions",
            "grant_cop": "Grant (COP)", "robust_feasible": "Feasible in every selected scenario",
        }), hide_index=True, width="stretch", alt="Preferred feasible portfolio in each scenario")
        with st.expander("Scenario assumptions and audit downloads"):
            st.dataframe(active_inputs, hide_index=True, width="stretch", alt="Explicit synthetic scenario assumptions")
            st.download_button("Download scenario inputs", active_inputs.to_csv(index=False), "robust_scenario_inputs.csv", "text/csv")
            st.download_button("Download full portfolio audit", robust_audit.to_csv(index=False), "robust_portfolio_audit.csv", "text/csv")
        st.caption(
            "All inputs are synthetic and owner-set. Package gains remain additive with "
            "non-overlapping participants; interactions, repayment dynamics and measurement "
            "value are not estimated. M1 has no direct employment effect. The no-additional-gain "
            "scenario can make every worst-case outcome zero: this is a limitation to discuss, "
            "not a probability statement. These are conditional comparisons, not funding recommendations."
        )

    st.subheader("Enumerate package sets on transitions and grant cash")
    st.caption(
        "All 256 package subsets are enumerated, filtered by the synthetic grant "
        "budget and optional zone coverage, and shown under three transparent "
        "orderings. The contract's concentration-HHI cap and risk posture are "
        "declared committee guardrails, not computed filters here. This is a "
        "rehearsal of the arithmetic, not an optimizer, an optimal allocation, "
        "or a funding recommendation."
    )
    universe = portfolio_universe(spine, cost_case.lower())
    covered = universe.loc[universe.n_delivery_zones >= min_zones]
    ranked = covered.loc[covered.grant_cop <= budget_cop].copy()
    if ranked.empty:
        st.info("No package set fits the current budget and zone constraint.")
    else:
        st.metric("Feasible package sets", f"{len(ranked):,}")

        base_top = ranked.sort_values(
            ["incremental_transitions_base", "grant_cop", "portfolio"],
            ascending=[False, True, True],
        ).head(12)
        robust_top = ranked.sort_values(
            ["maximin_transitions", "grant_cop", "portfolio"],
            ascending=[False, True, True],
        ).head(12)
        efficiency = ranked[ranked["incremental_transitions_base"] >= 5].sort_values(
            ["cost_per_transition_cop", "grant_cop", "portfolio"],
            ascending=[True, True, True],
        ).head(12)

        def _ranking_view(frame: pd.DataFrame) -> pd.DataFrame:
            return pd.DataFrame([
                {
                    "Portfolio": row.portfolio,
                    "Grant (COP M)": _millions(row.grant_cop),
                    "Net resource (COP M)": _millions(row.net_resource_cost_cop),
                    "Supported": row.n_supported,
                    "Transitions (base)": round(row.incremental_transitions_base, 1),
                    "Transitions (low)": round(row.incremental_transitions_low, 1),
                    "Transitions (high)": round(row.incremental_transitions_high, 1),
                    "Worst case": round(row.maximin_transitions, 1),
                    "Cost per transition (COP M)": (
                        _millions(row.cost_per_transition_cop)
                        if pd.notna(row.cost_per_transition_cop) else None
                    ),
                    "Zones": row.delivery_zones,
                }
                for row in frame.itertuples(index=False)
            ])

        rank_cols = st.columns(3)
        with rank_cols[0]:
            st.markdown("**Highest base-case transitions**")
            st.dataframe(
                _ranking_view(base_top),
                width="stretch",
                hide_index=True,
                column_config={
                    "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
                    "Net resource (COP M)": st.column_config.NumberColumn(format="%.1f"),
                    "Cost per transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
                },
            )
        with rank_cols[1]:
            st.markdown("**Robust: highest worst case**")
            st.dataframe(
                _ranking_view(robust_top),
                width="stretch",
                hide_index=True,
                column_config={
                    "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
                    "Net resource (COP M)": st.column_config.NumberColumn(format="%.1f"),
                    "Cost per transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
                },
            )
        with rank_cols[2]:
            st.markdown("**Lowest cost per modeled transition**")
            st.caption("Only sets with at least 5 modeled base-case transitions.")
            if efficiency.empty:
                st.info("No set meets the 5-transition floor.")
            else:
                st.dataframe(
                    _ranking_view(efficiency),
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
                        "Net resource (COP M)": st.column_config.NumberColumn(format="%.1f"),
                        "Cost per transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
                    },
                )

        scatter = ranked.copy()
        scatter["grant_m"] = scatter["grant_cop"].map(_millions)
        scatter["measurement"] = scatter["includes_measurement"].map(
            {True: "includes M1 measurement", False: "delivery only"}
        )
        scatter_figure = px.scatter(
            scatter,
            x="grant_m",
            y="incremental_transitions_base",
            color="measurement",
            hover_name="portfolio",
            labels={
                "grant_m": "Grant cash (COP M)",
                "incremental_transitions_base": "Modeled incremental transitions (base)",
                "measurement": "Package mix",
            },
            title="Feasible package sets: grant cash vs modeled transitions",
        )
        scatter_figure.update_layout(height=430, legend_title_text="Package mix")
        st.plotly_chart(scatter_figure, width="stretch")
        st.caption(
            "Points above and to the left are cheaper per modeled transition. "
            "M1 adds cost without adding transitions; it is a measurement choice, "
            "not an employment lever. No probability is attached to either case."
        )

        st.subheader("Budget sensitivity")
        sensitivity_rows = []
        for test_budget in (25, 45, 70):
            test = covered.loc[covered.grant_cop <= test_budget * COP_M]
            if test.empty:
                sensitivity_rows.append({"Budget (COP M)": test_budget, "Feasible set": "none"})
                continue
            best_base = test.sort_values(
                ["incremental_transitions_base", "grant_cop"], ascending=[False, True]
            ).iloc[0]
            best_robust = test.sort_values(
                ["maximin_transitions", "grant_cop"], ascending=[False, True]
            ).iloc[0]
            efficient = test[test["incremental_transitions_base"] >= 5]
            best_cost = (
                efficient.sort_values("cost_per_transition_cop").iloc[0]
                if not efficient.empty else None
            )
            sensitivity_rows.append({
                "Budget (COP M)": test_budget,
                "Best base portfolio": best_base["portfolio"],
                "Base transitions": round(best_base["incremental_transitions_base"], 1),
                "Best worst-case portfolio": best_robust["portfolio"],
                "Worst-case transitions": round(best_robust["maximin_transitions"], 1),
                "Lowest cost/transition set": (
                    best_cost["portfolio"] if best_cost is not None else "—"
                ),
                "Cost per transition (COP M)": (
                    _millions(best_cost["cost_per_transition_cop"])
                    if best_cost is not None else None
                ),
            })
        st.dataframe(
            pd.DataFrame(sensitivity_rows),
            width="stretch",
            hide_index=True,
            column_config={
                "Cost per transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
            },
        )
        st.caption(
            "The same synthetic effect table is used at every budget. The table "
            "shows how the arithmetic changes with the budget, not how the world "
            "would change."
        )


if not public_view or public_view == "Allocation":
    with st.container() if public_view else tabs[1]:
        render_allocation()


def render_costs_flows():
    st.subheader("Project-linked synthetic cost ledger")
    st.caption(
        "The ledger lines are the base case and their grant lines reconcile exactly "
        "to `packages.cost_base_cop`. The low/high package cost case changes grant "
        "cash in the headline metrics; it is a package-range sensitivity, not an "
        "alternate line-item ledger. Investment principal, in-kind resources and "
        "participant time are shown separately and are never added into a single "
        "'total cost'."
    )
    ledger_ids = selected_ids
    selected_ledger = ledger[ledger["package_id"].isin(ledger_ids)].copy()
    components = package_cost_components(spine, ledger_ids, cost_case.lower())

    if not ledger_ids:
        st.info(
            "BAU / no new package: there are no package-linked grant, investment, "
            "in-kind or participant-time lines to show."
        )

    ledger_cols = st.columns(4)
    ledger_cols[0].metric("Grant cash", _fmt_money(components["grant_cop"]), help=f"{cost_case.lower()} case")
    ledger_cols[1].metric(
        "Investment principal",
        _fmt_money(
            selected_ledger.loc[selected_ledger["cost_type"].eq("investment"), "amount_cop"].sum()
        ),
        help="separate instrument",
    )
    ledger_cols[2].metric(
        "Unrecovered principal",
        _fmt_money(components["unrecovered_investment_cop"]),
        help="added only to net resource cost",
    )
    ledger_cols[3].metric(
        "Participant time",
        f"{components['participant_hours']:,.0f} hours",
        help="unpriced",
    )

    reconciliation = packages[packages["package_id"].isin(ledger_ids)][[
        "package_id", "package_name", "cost_base_cop"
    ]].copy()
    grant_by_package = (
        selected_ledger[selected_ledger["cost_type"].eq("grant")]
        .groupby("package_id")["amount_cop"].sum()
        .rename("ledger_grant_cop")
    )
    reconciliation = reconciliation.merge(
        grant_by_package, left_on="package_id", right_index=True, how="left"
    )
    reconciliation["ledger_grant_cop"] = reconciliation["ledger_grant_cop"].fillna(0)
    reconciliation["difference_cop"] = (
        reconciliation["ledger_grant_cop"] - reconciliation["cost_base_cop"]
    )
    reconciliation["Grant (COP M)"] = reconciliation["ledger_grant_cop"].map(_millions)
    reconciliation["Package base (COP M)"] = reconciliation["cost_base_cop"].map(_millions)
    reconciliation["Difference (COP M)"] = reconciliation["difference_cop"].map(_millions)
    st.markdown("#### Grant reconciliation")
    st.dataframe(
        reconciliation[[
            "package_id", "package_name", "Grant (COP M)",
            "Package base (COP M)", "Difference (COP M)",
        ]],
        width="stretch",
        hide_index=True,
        column_config={
            "Grant (COP M)": st.column_config.NumberColumn(format="%.2f"),
            "Package base (COP M)": st.column_config.NumberColumn(format="%.2f"),
            "Difference (COP M)": st.column_config.NumberColumn(format="%.2f"),
        },
    )

    st.markdown("#### Ledger lines")
    st.dataframe(
        selected_ledger[[
            "ledger_id", "package_id", "project_id", "zone", "line_id",
            "cost_category", "cost_type", "description", "quantity", "unit",
            "unit_cost_cop", "amount_cop", "resource_value_cop", "payment_quarter",
            "funder", "recipient", "instrument", "recoverable",
            "repayment_amount_cop", "provenance_class", "source_document",
            "source_page", "verified",
        ]].rename(columns={
            "ledger_id": "Ledger",
            "package_id": "Package",
            "project_id": "Project",
            "zone": "Zone",
            "line_id": "Line",
            "cost_category": "Category",
            "cost_type": "Cost type",
            "description": "Description",
            "quantity": "Quantity",
            "unit": "Unit",
            "unit_cost_cop": "Unit cost (COP)",
            "amount_cop": "Amount (COP)",
            "resource_value_cop": "Resource value (COP)",
            "payment_quarter": "Payment quarter",
            "funder": "Funder",
            "recipient": "Recipient",
            "instrument": "Instrument",
            "recoverable": "Recoverable",
            "repayment_amount_cop": "Repayment (COP)",
            "provenance_class": "Provenance",
            "source_document": "Source document",
            "source_page": "Source page",
            "verified": "Verified",
        }),
        width="stretch",
        hide_index=True,
    )

    st.markdown("#### Grant cash by payment quarter")
    flow = (
        selected_ledger[selected_ledger["cost_type"].eq("grant")]
        .groupby(["payment_quarter", "package_id"], as_index=False)["amount_cop"]
        .sum()
    )
    if flow.empty:
        st.info("No grant lines for the selected set.")
    else:
        flow["grant_m"] = flow["amount_cop"].map(_millions)
        flow_figure = px.bar(
            flow,
            x="payment_quarter",
            y="grant_m",
            color="package_id",
            barmode="stack",
            labels={
                "payment_quarter": "Synthetic payment quarter",
                "grant_m": "Grant cash (COP M)",
                "package_id": "Package",
            },
            title="Synthetic grant payment schedule",
        )
        flow_figure.update_layout(height=350, legend_title_text="Package")
        st.plotly_chart(flow_figure, width="stretch")
        st.caption(
            "The ledger's payment dates are synthetic scheduling values, not "
            "actual disbursement dates."
        )

    st.markdown("#### Non-cash resources")
    st.markdown(
        f"- **Priced in-kind value:** {_fmt_money(components['in_kind_value_cop'])} "
        "(delivery-partner resources, excluded from grant cash).\n"
        f"- **Participant time:** {components['participant_hours']:,.0f} hours, "
        "unpriced and not converted to COP.\n"
        "- **Investment principal:** kept separate from grant; only the "
        "unrecovered portion enters net resource cost."
    )


if not public_view or public_view == "Costs & flows":
    with st.container() if public_view else tabs[2]:
        render_costs_flows()


def render_definitions():
    st.subheader("Outcome definition")
    st.markdown(
        f"**{definition['outcome_name']}.** Numerator: {definition['numerator']}. "
        f"Denominator: {definition['denominator']}. Horizon: {definition['horizon']}. "
        f"Missing-outcome rule: {definition['missing_outcome_rule']}."
    )
    st.caption(
        f"Evidence status: `{definition['evidence_status']}`. "
        f"Version: `{definition['version']}`."
    )

    st.subheader("What the numbers are and are not")
    st.markdown(
        """
- **The transition rate** is the share of completed follow-ups in paid work at 12 months. Missing follow-up is reported separately and never coded as unemployed.
- **The effect** is supported minus comparison in the synthetic cohort. The comparison group is not randomised; the interval describes sampling-style uncertainty, not identification.
- **Low / base / high** are stress cases. Low is base minus 8 pp; high is base plus 8 pp. They are not confidence intervals, probabilities, or forecasts.
- **Cost per modeled transition** is net resource cost divided by modeled incremental transitions. It is not cost-effectiveness, ROI, or value for money.
- **Grant cash**, **investment principal**, **in-kind value** and **participant time** are separate. They are never summed into one total.
- **The portfolio ranking** is exhaustive enumeration of synthetic package sets, not an optimizer and not a funding recommendation.
"""
    )

    st.subheader("Replaceable files")
    st.markdown(
        """
| File | Grain | Key columns |
|---|---|---|
| `financial_layer/data/employment_cohort_synthetic.csv` | person | `person_id`, `package_id`, `arm`, `in_paid_work_baseline`, `followup_completed`, `in_paid_work_12m` |
| `financial_layer/data/employment_cost_ledger_synthetic.csv` | ledger line | `ledger_id`, `package_id`, `project_id`, `cost_type`, `amount_cop`, `instrument`, `repayment_amount_cop` |
| `financial_layer/data/package_employment_effects.csv` | package × case | `package_id`, `case`, `effect_pp`, `n_supported`, `n_comparison`, `method` |
| `financial_layer/data/outcome_definitions.csv` | outcome | `outcome_id`, numerator, denominator, missing-outcome rule |
"""
    )
    st.caption(
        "Replace a synthetic file only when the source document, provenance class "
        "and verification status exist. Keep the same columns so the model does "
        "not need to be rewritten. See docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md for "
        "the real-data search and collection plan."
    )

    with st.expander("Legacy operational preference index (not used for ranking)"):
        st.warning(
            "This is the old preference index over three operational proxies "
            "(women completers, prototype milestones, follow-up records). It is "
            "retained only for continuity and is explicitly not the decision "
            "criterion. Do not compare it across weight sets.",
            icon=":material/history:",
        )
        if not selected_ids:
            st.info("BAU / no new package: the legacy preference index is not defined for an empty package set.")
        else:
            legacy_data = load_data()
            legacy_rows = selected_consequences(
                legacy_data, selected_ids, "base", "reference"
            )
            legacy_metrics = aggregate_consequences(legacy_rows)
            legacy_weights = {
                "women_completers": 0.50,
                "prototype_milestones": 0.30,
                "followup_records": 0.20,
            }
            legacy_index = demo_preference_index(legacy_metrics, legacy_weights)
            st.metric("Legacy preference index", f"{legacy_index:.3f}", "operational proxy only")
            st.json(legacy_metrics)


if not public_view or public_view == "Definitions":
    with st.container() if public_view else tabs[3]:
        render_definitions()
