#!/usr/bin/env python
"""Outcome-first view with observed source KPIs and fixed synthetic scenarios."""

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

from financial_layer.model import (
    cohort_transition_summary,
    load_employment_spine,
    load_employment_synthetic_data,
    observed_job_data_check,
    package_employment_table,
    synthetic_employment_summary,
)


GROUPS = {
    "All baseline-eligible people": "all",
    "Women": "women",
    "Project-labelled young people": "young",
    "Women and project-labelled young people": "women_young",
}
CASE_LABELS = {"Low stress case": "low", "Base planning case": "base", "High stress case": "high"}


def _observed_mode() -> None:
    rows = observed_job_data_check()
    has_job_total = rows["reported_total_jobs"].notna()
    positive_total = rows["reported_total_jobs"].gt(0)
    valid_count = int(rows["validated"].fillna(False).sum())
    women_shares = int(rows["women_share_of_reported_jobs"].notna().sum())
    young_shares = int(rows["young_people_share_of_reported_jobs"].notna().sum())

    st.subheader("Observed aggregate job records")
    st.caption(
        "Source-derived records from analysis/synthetic_kpis.csv. That filename is historical: "
        "these rows are normalized aggregate source records, not synthetic participants."
    )
    st.info(
        "This source can describe reported job counts and their demographic composition. It does "
        "not identify whether work is paid or sustained, who was out of work at entry, or who is "
        "in work 12 months later. It has no participant-level counterfactual."
    )

    with st.container(horizontal=True):
        st.metric("Source KPI records", f"{len(rows):,}")
        st.metric("Records with a reported job total", f"{int(has_job_total.sum()):,}")
        st.metric("Records with positive denominators", f"{int(positive_total.sum()):,}")
        st.metric("Women shares calculable", f"{women_shares:,}")
        st.metric("Young-person shares calculable", f"{young_shares:,}")
        st.metric("Validated source records", f"{valid_count:,}")

    networks = sorted(rows["network_name"].dropna().astype(str).unique().tolist())
    selected_networks = st.multiselect(
        "Networks to display",
        networks,
        default=networks,
        key="employment_observed_networks",
    )
    plot_rows = rows[rows["network_name"].astype(str).isin(selected_networks)].copy()
    chart_mode = st.segmented_control(
        "Observed-data graphic",
        ["Reported counts", "Share of reported total"],
        default="Reported counts",
        key="employment_observed_chart_mode",
    )

    if chart_mode == "Reported counts":
        long = plot_rows.melt(
            id_vars=["quarter", "network_name", "source_record_id"],
            value_vars=[
                "reported_total_jobs", "reported_women_jobs",
                "reported_young_people_jobs",
            ],
            var_name="measure",
            value_name="reported_count",
        ).dropna(subset=["reported_count"])
        long["measure"] = long["measure"].map({
            "reported_total_jobs": "Total reported jobs",
            "reported_women_jobs": "Reported jobs: women",
            "reported_young_people_jobs": "Reported jobs: young people",
        })
        if long.empty:
            st.info("No job counts are available for the selected networks.")
        else:
            figure = px.bar(
                long,
                x="quarter",
                y="reported_count",
                color="measure",
                barmode="group",
                facet_col="network_name" if len(selected_networks) > 1 else None,
                hover_data=["source_record_id"],
                labels={
                    "quarter": "Reported period",
                    "reported_count": "Reported count",
                    "measure": "Measure",
                    "network_name": "Network",
                },
                title="Reported job counts by period",
            )
            figure.update_layout(height=440, legend_title_text="Reported measure")
            st.plotly_chart(figure, width="stretch")
    else:
        share_rows = plot_rows[positive_total.loc[plot_rows.index]].copy()
        long = share_rows.melt(
            id_vars=["quarter", "network_name", "source_record_id", "row_check_flags"],
            value_vars=[
                "women_share_of_reported_jobs",
                "young_people_share_of_reported_jobs",
            ],
            var_name="group",
            value_name="share",
        ).dropna(subset=["share"])
        long["group"] = long["group"].map({
            "women_share_of_reported_jobs": "Women",
            "young_people_share_of_reported_jobs": "Young people",
        })
        if long.empty:
            st.info("No shares can be calculated for the selected networks.")
        else:
            figure = px.line(
                long,
                x="quarter",
                y="share",
                color="group",
                line_group="network_name",
                symbol="network_name",
                markers=True,
                hover_data=["network_name", "source_record_id", "row_check_flags"],
                labels={
                    "quarter": "Reported period",
                    "share": "Share of reported total",
                    "group": "Reported subgroup",
                    "network_name": "Network",
                },
                title="Women’s and young-person shares of reported jobs",
            )
            figure.update_yaxes(tickformat=".0%")
            figure.update_layout(height=440, legend_title_text="Reported subgroup")
            st.plotly_chart(figure, width="stretch")

    st.caption(
        "Zero totals have no defined share. Categories may overlap. Values above 100% remain "
        "visible for audit and are flagged; they are not treated as valid composition estimates."
    )

    observed_view = rows.rename(columns={
        "source_record_id": "Source record",
        "network_name": "Network",
        "quarter": "Period",
        "zone_name": "Zone",
        "reported_total_jobs": "Reported total jobs",
        "reported_women_jobs": "Reported jobs: women",
        "reported_young_people_jobs": "Reported jobs: young people",
        "women_share_of_reported_jobs": "Women / reported total",
        "young_people_share_of_reported_jobs": "Young people / reported total",
        "validation_status": "Source validation status",
        "validated": "Validated",
        "source_data_quality_flags": "Original source flags",
        "row_check_flags": "Row-level check flags",
    })[[
        "Source record", "Network", "Zone", "Period",
        "Reported total jobs", "Reported jobs: women",
        "Reported jobs: young people", "Women / reported total",
        "Young people / reported total", "Source validation status", "Validated",
        "Original source flags", "Row-level check flags",
    ]].copy()
    observed_view["Validated"] = observed_view["Validated"].map(
        {True: "Yes", False: "No"}
    ).fillna("Unknown")
    st.markdown("#### Row-level source check")
    st.dataframe(
        observed_view,
        width="stretch",
        hide_index=True,
        column_config={
            "Women / reported total": st.column_config.NumberColumn(format="percent"),
            "Young people / reported total": st.column_config.NumberColumn(format="percent"),
        },
    )


def _synthetic_mode() -> None:
    data = load_employment_synthetic_data()
    definition = data["definitions"].set_index("outcome_id").loc["paid_work_transition_12m"]
    scenarios = data["scenarios"]
    financing = data["financing"]

    st.subheader("Fixed synthetic employment scenarios")
    st.warning(
        "Every value in this view is a fixed synthetic assumption. These are not participant "
        "records, observed outcomes, causal effects, forecasts, or probabilities.",
        icon=":material/science:",
    )

    control_cols = st.columns(5)
    with control_cols[0]:
        selected_case_label = st.selectbox(
            "Outcome scenario",
            list(CASE_LABELS),
            index=1,
            key="employment_synthetic_case",
        )
    with control_cols[1]:
        selected_group_label = st.selectbox(
            "Population to inspect",
            list(GROUPS),
            key="employment_synthetic_group",
        )
    default_with_followup = float(scenarios["with_intervention_followup_rate"].iloc[0])
    default_counterfactual_followup = float(scenarios["counterfactual_followup_rate"].iloc[0])
    with control_cols[2]:
        with_followup_percent = st.slider(
            "With-program status observed",
            min_value=50,
            max_value=100,
            value=int(round(default_with_followup * 100)),
            step=1,
            format="%d%%",
            key="employment_with_followup_completion",
            help="Temporary measurement-completeness assumption. This does not change the fixed CSV.",
        )
    with control_cols[3]:
        counterfactual_followup_percent = st.slider(
            "Counterfactual status observed",
            min_value=50,
            max_value=100,
            value=int(round(default_counterfactual_followup * 100)),
            step=1,
            format="%d%%",
            key="employment_counterfactual_followup_completion",
            help="Allows follow-up completion to differ between the two synthetic scenario arms.",
        )
    with control_cols[4]:
        with_shift_pp = st.slider(
            "With-program rate adjustment",
            min_value=-10,
            max_value=10,
            value=0,
            step=1,
            format="%+d pp",
            key="employment_with_rate_shift",
            help="Temporary what-if adjustment applied to the selected synthetic case.",
        )
    counterfactual_shift_pp = st.slider(
        "Counterfactual rate adjustment (percentage points)",
        min_value=-10,
        max_value=10,
        value=0,
        step=1,
        format="%+d pp",
        key="employment_counterfactual_rate_shift",
        help="Temporary what-if adjustment to the without-intervention scenario.",
    )

    selected_case = CASE_LABELS[selected_case_label]
    selected_group = GROUPS[selected_group_label]
    with_followup_rate = with_followup_percent / 100.0
    counterfactual_followup_rate = counterfactual_followup_percent / 100.0
    with_shift = with_shift_pp / 100.0
    counterfactual_shift = counterfactual_shift_pp / 100.0
    summary = synthetic_employment_summary(
        scenarios,
        selected_case,
        selected_group,
        with_followup_rate,
        counterfactual_followup_rate,
        with_shift,
        counterfactual_shift,
    )

    st.markdown(
        f"**{definition['outcome_name']}:** {definition['numerator']} among "
        f"{definition['denominator']}. Women and project-labelled young people are shown "
        "separately; the intersection is available."
    )
    with st.container(horizontal=True):
        st.metric("Synthetic baseline cohort", f"{summary['cohort_size']:,.0f}")
        st.metric("With-program statuses observed", f"{summary['with_followup_respondents']:,.1f}")
        st.metric("Counterfactual statuses observed", f"{summary['counterfactual_followup_respondents']:,.1f}")
        st.metric(
            "With-program rate among respondents",
            f"{summary['with_intervention_rate_respondents']:.1%}",
        )
        st.metric(
            "Counterfactual rate among respondents",
            f"{summary['counterfactual_rate_respondents']:.1%}",
        )
        st.metric(
            "Scenario contrast using respondent rates for missing outcomes",
            f"{summary['scenario_difference_mar']:+.1%}",
            f"{summary['scenario_difference_people_mar']:+,.1f} people",
            delta_color="off",
        )

    st.caption(
        "The point contrast assumes missing 12-month outcomes have the same transition rate as "
        "respondents within each scenario arm. The bounds below assign all missing outcomes to "
        "no transition or to a transition separately in each arm. They are assumption bounds, not confidence intervals."
    )

    chart_cols = st.columns(2)
    with chart_cols[0]:
        rate_figure = go.Figure()
        rate_figure.add_trace(go.Bar(
            x=["Counterfactual", "With intervention"],
            y=[
                summary["counterfactual_rate_respondents"],
                summary["with_intervention_rate_respondents"],
            ],
            marker_color=["#8b9b9b", "#396c72"],
            text=[
                f"{summary['counterfactual_rate_respondents']:.1%}",
                f"{summary['with_intervention_rate_respondents']:.1%}",
            ],
            textposition="outside",
            hovertemplate="%{x}<br>%{y:.1%} of follow-up respondents<extra></extra>",
        ))
        rate_figure.update_layout(
            title=f"{selected_case_label}: 12-month paid-work scenario rates",
            yaxis_title="Rate among follow-up respondents",
            yaxis=dict(tickformat=".0%", range=[0, 1]),
            xaxis_title="",
            height=380,
            showlegend=False,
            margin=dict(l=20, r=20, t=60, b=40),
        )
        st.plotly_chart(rate_figure, width="stretch")

    with chart_cols[1]:
        measurement_figure = go.Figure(go.Bar(
            x=[
                "With-program status observed", "With-program status missing",
                "Counterfactual status observed", "Counterfactual status missing",
            ],
            y=[
                summary["with_followup_respondents"], summary["with_followup_missing"],
                summary["counterfactual_followup_respondents"],
                summary["counterfactual_followup_missing"],
            ],
            marker_color=["#396c72", "#d8aa63", "#8b9b9b", "#d8aa63"],
            text=[
                f"{summary['with_followup_respondents']:,.1f}",
                f"{summary['with_followup_missing']:,.1f}",
                f"{summary['counterfactual_followup_respondents']:,.1f}",
                f"{summary['counterfactual_followup_missing']:,.1f}",
            ],
            textposition="outside",
            hovertemplate="%{x}<br>%{y:,.1f} synthetic people<extra></extra>",
        ))
        measurement_figure.update_layout(
            title="Measurement coverage assumption",
            yaxis_title="Synthetic people in selected population",
            xaxis_title="",
            height=380,
            showlegend=False,
            margin=dict(l=20, r=20, t=60, b=40),
        )
        st.plotly_chart(measurement_figure, width="stretch")

    st.subheader("Decision sensitivity: scenario difference and missing-outcome bounds")
    difference_rows = []
    for case_label, case_id in CASE_LABELS.items():
        case_summary = synthetic_employment_summary(
            scenarios,
            case_id,
            selected_group,
            with_followup_rate,
            counterfactual_followup_rate,
            with_shift,
            counterfactual_shift,
        )
        difference_rows.append((case_id, case_label, case_summary))
    decision_figure = go.Figure()
    for case_id, case_label, case_summary in difference_rows:
        point = case_summary["scenario_difference_mar"] * 100
        low = case_summary["scenario_difference_lower"] * 100
        high = case_summary["scenario_difference_upper"] * 100
        decision_figure.add_trace(go.Scatter(
            x=[point],
            y=[case_label],
            mode="markers",
            name=case_label,
            marker=dict(size=12, color={"low": "#a95c4b", "base": "#396c72", "high": "#8b6aa8"}[case_id]),
            error_x=dict(
                type="data",
                symmetric=False,
                array=[max(high - point, 0.0)],
                arrayminus=[max(point - low, 0.0)],
                thickness=2,
                width=6,
            ),
            customdata=[[
                case_summary["scenario_difference_people_mar"],
                case_summary["scenario_difference_people_lower"],
                case_summary["scenario_difference_people_upper"],
            ]],
            hovertemplate=(
                "%{y}<br>Point contrast: %{x:+.1f} pp"
                "<br>People under respondent-rate assumption: %{customdata[0]:+.1f}"
                "<br>Missing-outcome bounds: %{customdata[1]:+.1f} to %{customdata[2]:+.1f} people"
                "<extra></extra>"
            ),
        ))
    decision_figure.add_vline(x=0, line_dash="dash", line_color="#6f7777")
    decision_figure.update_layout(
        xaxis_title="With-intervention minus counterfactual (percentage points)",
        yaxis_title="Named synthetic case",
        height=330,
        showlegend=False,
        margin=dict(l=20, r=20, t=25, b=55),
    )
    st.plotly_chart(decision_figure, width="stretch")

    case_rows = scenarios[scenarios["scenario_id"].eq(selected_case)]
    subgroup_results = []
    for group_row in case_rows.itertuples(index=False):
        group_summary = synthetic_employment_summary(
            scenarios,
            selected_case,
            group_row.group_id,
            with_followup_rate,
            counterfactual_followup_rate,
            with_shift,
            counterfactual_shift,
        )
        subgroup_results.append({
            "Synthetic subgroup": group_row.group_label,
            "Baseline cohort": group_summary["cohort_size"],
            "With-intervention respondent rate": group_summary["with_intervention_rate_respondents"],
            "Counterfactual respondent rate": group_summary["counterfactual_rate_respondents"],
            "Scenario contrast (pp)": 100 * group_summary["scenario_difference_mar"],
            "Missing-outcome bounds (pp)": (
                f"{100 * group_summary['scenario_difference_lower']:+.1f} to "
                f"{100 * group_summary['scenario_difference_upper']:+.1f}"
            ),
        })
    subgroup_view = pd.DataFrame(subgroup_results).drop_duplicates("Synthetic subgroup")
    st.dataframe(
        subgroup_view,
        width="stretch",
        hide_index=True,
        column_config={
            "With-intervention respondent rate": st.column_config.NumberColumn(format="percent"),
            "Counterfactual respondent rate": st.column_config.NumberColumn(format="percent"),
            "Scenario contrast (pp)": st.column_config.NumberColumn(format="%+.1f pp"),
        },
    )
    st.caption(
        "Women and project-labelled young-person rows overlap. Do not add subgroup counts or scenario differences."
    )

    st.subheader("Separate synthetic financing flows")
    grant_flows = financing[financing["flow_type"].eq("grant_expenditure")].copy()
    grant_flows["COP millions"] = grant_flows["amount_cop"] / 1_000_000
    investment_flows = financing[financing["flow_type"].isin([
        "investment_principal_deployed", "investment_repayments", "principal_not_recovered",
    ])].copy()
    investment_flows["COP millions"] = investment_flows["amount_cop"] / 1_000_000
    finance_cols = st.columns(2)
    with finance_cols[0]:
        grant_figure = px.bar(
            grant_flows,
            x="scenario_id",
            y="COP millions",
            color="scenario_id",
            labels={"scenario_id": "Synthetic case", "COP millions": "Grant expenditure (COP M)"},
            title="Grant expenditure",
        )
        grant_figure.update_layout(showlegend=False, height=350)
        st.plotly_chart(grant_figure, width="stretch")
    with finance_cols[1]:
        investment_figure = px.bar(
            investment_flows,
            x="scenario_id",
            y="COP millions",
            color="flow_type",
            barmode="group",
            labels={
                "scenario_id": "Synthetic case",
                "COP millions": "Investment flow (COP M)",
                "flow_type": "Separate flow",
            },
            title="Investment principal and return flows",
        )
        investment_figure.update_layout(height=350, legend_title_text="Separate flow")
        st.plotly_chart(investment_figure, width="stretch")

    selected_flows = financing[financing["scenario_id"].eq(selected_case)].copy()
    selected_flows["amount_cop_m"] = selected_flows["amount_cop"] / 1_000_000
    st.dataframe(
        selected_flows[["flow_type", "amount_cop_m", "price_year", "relationship", "evidence_status", "assumption_note"]].rename(columns={
            "flow_type": "Flow",
            "amount_cop_m": "Amount (COP M)",
            "price_year": "Price year",
            "relationship": "Relationship",
            "evidence_status": "Evidence status",
            "assumption_note": "Assumption note",
        }),
        width="stretch",
        hide_index=True,
        column_config={"Amount (COP M)": st.column_config.NumberColumn(format="%.1f")},
    )
    st.caption(
        "Grant expenditure and investment principal are not combined. Recycled capital is a subset "
        "of repayments and is excluded from the grouped chart to avoid double counting."
    )

    selected_grant = float(selected_flows.loc[
        selected_flows["flow_type"].eq("grant_expenditure"), "amount_cop"
    ].sum())
    selected_principal = float(selected_flows.loc[
        selected_flows["flow_type"].eq("investment_principal_deployed"), "amount_cop"
    ].sum())
    if selected_group != "all":
        st.info(
            "Per-person financing ratios are shown only for the full synthetic cohort because "
            "the dataset does not allocate grant or investment flows to demographic subgroups."
        )
    elif summary["scenario_difference_lower"] <= 0:
        st.warning(
            "The missing-outcome bounds include zero or a negative scenario difference. "
            "Grant per modeled scenario difference and investment principal per scenario difference are unstable/undefined."
        )
    else:
        grant_cost_low = selected_grant / summary["scenario_difference_people_upper"]
        grant_cost_high = selected_grant / summary["scenario_difference_people_lower"]
        investment_scale_low = selected_principal / summary["scenario_difference_people_upper"]
        investment_scale_high = selected_principal / summary["scenario_difference_people_lower"]
        st.markdown("##### Full-cohort ratios under the selected synthetic case")
        ratio_cols = st.columns(2)
        ratio_cols[0].metric(
            "Grant per modeled scenario difference",
            f"COP {grant_cost_low / 1_000_000:,.1f}–{grant_cost_high / 1_000_000:,.1f}M",
        )
        ratio_cols[1].metric(
            "Investment principal per modeled scenario difference",
            f"COP {investment_scale_low / 1_000_000:,.1f}–{investment_scale_high / 1_000_000:,.1f}M",
        )
        st.caption(
            "These ranges divide separate synthetic financing flows by the missing-outcome bounds. "
            "They are not causal cost-effectiveness or ROI estimates."
        )

    with st.expander("Dataset definition and assumptions", expanded=False):
        st.markdown(
            """
- **Fixed files:** `financial_layer/data/employment_synthetic_scenarios.csv` and `employment_synthetic_financing.csv`. They are versioned inputs; the app does not generate random records or write slider changes back to disk.
- **Outcome definition:** `financial_layer/data/outcome_definitions.csv`, keyed by `paid_work_transition_12m`. The prototype uses a 12-month interview and paid employee or self-employment definition; the instrument and verification protocol remain to be specified.
- **Population:** a hypothetical cohort of 400 people assumed not to be in paid work at entry. The four demographic cells are an illustrative split, not the actual W4P participant composition.
- **Outcome:** assumed paid work at 12 months among follow-up respondents. The dataset has no job-quality score. Contract, social-protection, earnings and job-duration measures need separate definitions and evidence.
- **Counterfactual:** a named without-intervention scenario under ordinary labor-market conditions. The scenario contrast is not causal because no comparison design or effect evidence supports the assumed rates.
- **Youth and gender labels:** the source data do not establish a youth age cutoff. The synthetic youth flag is only a demonstration label. The simplified women/not-recorded-as-women split does not represent all gender identities.
- **Uncertainty:** low/base/high cases are stress scenarios without probabilities. The displayed missing-outcome bounds assign all missing statuses to no transition or transition separately by scenario arm; they are not confidence intervals. Follow-up completion may differ by arm.
- **Finance:** COP amounts are invented 2026 planning values. Recycled capital is included in gross repayments and must not be added again. Grant outlay and investment principal remain separate.
"""
        )


def _cohort_mode() -> None:
    spine = load_employment_spine()
    cohort = spine["cohort"]
    table = package_employment_table(spine)
    summary = cohort_transition_summary(cohort)
    comparison = summary[summary["package_id"].eq("COMPARISON")].iloc[0]

    st.subheader("Synthetic baseline / endline cohort")
    st.warning(
        "This is a person-level synthetic cohort, not participant data. It exists to "
        "make the schema, transition arithmetic and missing-follow-up rule inspectable. "
        "The comparison group is not randomised; no effect here is causal.",
        icon=":material/science:",
    )

    with st.container(horizontal=True):
        st.metric("Cohort", f"{len(cohort):,}")
        st.metric(
            "Supported / comparison",
            f"{int(cohort['arm'].eq('supported').sum()):,} / "
            f"{int(cohort['arm'].eq('comparison').sum()):,}",
        )
        st.metric("Follow-up completed", f"{cohort['followup_completed'].mean():.1%}")
        st.metric("Comparison 12-month rate", f"{comparison['transition_rate']:.1%}")
        st.metric(
            "Modeled transitions (all packages)",
            f"{table['incremental_transitions'].sum():.1f}",
            "additive synthetic assumption",
        )

    st.caption(
        "The denominator is people not in paid work at support entry. A missing "
        "12-month interview is blank and reported separately; it is never coded as "
        "unemployed. Wilson bounds describe sampling-style uncertainty in this "
        "synthetic file, not a causal interval."
    )

    st.markdown("#### Package cohorts")
    view = pd.DataFrame([
        {
            "Package": row.package_id,
            "Name": row.package_name,
            "Assigned": row.n_assigned,
            "Follow-up": row.followup_completion,
            "12-month rate": row.transition_rate,
            "Wilson 95%": (
                f"{row.wilson_low:.1%}–{row.wilson_high:.1%}"
                if pd.notna(row.wilson_low) else "—"
            ),
            "Effect vs comparison (pp)": (
                f"{row.effect_pp_base:+.1f} "
                f"(95% {row.effect_ci_low:+.1f} to {row.effect_ci_high:+.1f})"
                if row.package_id != "M1" else "measurement only"
            ),
            "Grant (COP M)": row.grant_cop / 1_000_000,
            "Cost per modeled transition (COP M)": (
                row.cost_per_transition_cop / 1_000_000
                if pd.notna(row.cost_per_transition_cop) else None
            ),
            "Provenance": row.provenance_class,
        }
        for row in table.itertuples(index=False)
    ])
    st.dataframe(
        view,
        width="stretch",
        hide_index=True,
        column_config={
            "Follow-up": st.column_config.NumberColumn(format="percent"),
            "12-month rate": st.column_config.NumberColumn(format="percent"),
            "Grant (COP M)": st.column_config.NumberColumn(format="%.1f"),
            "Cost per modeled transition (COP M)": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    chart = table[~table["package_id"].eq("M1")].copy()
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
        text=[f"{value:.1%}" for value in chart["transition_rate"]],
        textposition="outside",
        hovertemplate="%{x}<br>%{y:.1%} in paid work at 12 months<extra></extra>",
    ))
    figure.add_hline(
        y=float(comparison["transition_rate"]),
        line_dash="dash",
        line_color="#8b6aa8",
        annotation_text=f"comparison {comparison['transition_rate']:.1%}",
        annotation_position="top left",
    )
    figure.update_layout(
        title="12-month paid-work transition by package cohort",
        yaxis_title="Rate among completed follow-ups",
        yaxis=dict(tickformat=".0%", range=[0, 0.75]),
        xaxis_title="",
        height=430,
        margin=dict(l=20, r=20, t=70, b=120),
        showlegend=False,
    )
    st.plotly_chart(figure, width="stretch")

    st.markdown("#### Follow-up completeness")
    completeness = summary.copy()
    completeness["Follow-up"] = completeness["followup_completion"]
    st.dataframe(
        completeness[[
            "package_id", "arm", "n_assigned", "n_followup", "n_missing", "Follow-up"
        ]].rename(columns={
            "package_id": "Package",
            "arm": "Arm",
            "n_assigned": "Assigned",
            "n_followup": "Completed",
            "n_missing": "Missing",
        }),
        width="stretch",
        hide_index=True,
        column_config={"Follow-up": st.column_config.NumberColumn(format="percent")},
    )
    st.caption(
        "Missing follow-up is retained in the file as a blank outcome with "
        "`followup_completed = 0`. The rate denominator is completed follow-ups; "
        "the completeness table is the denominator check."
    )

    st.markdown("#### Person-level records")
    st.caption(
        "Synthetic study IDs only. Never place cédula numbers or other direct "
        "identifiers in a shared cohort file."
    )
    filter_cols = st.columns(3)
    with filter_cols[0]:
        package_filter = st.multiselect(
            "Package",
            sorted(cohort["package_id"].unique().tolist()),
            default=sorted(cohort["package_id"].unique().tolist()),
            key="cohort_package_filter",
        )
    with filter_cols[1]:
        gender_filter = st.multiselect(
            "Gender group",
            sorted(cohort["gender_group"].unique().tolist()),
            default=sorted(cohort["gender_group"].unique().tolist()),
            key="cohort_gender_filter",
        )
    with filter_cols[2]:
        youth_filter = st.multiselect(
            "Youth group",
            sorted(cohort["project_youth_group"].unique().tolist()),
            default=sorted(cohort["project_youth_group"].unique().tolist()),
            key="cohort_youth_filter",
        )
    followup_filter = st.segmented_control(
        "Follow-up status",
        ["All", "Completed", "Missing"],
        default="All",
        key="cohort_followup_filter",
    )
    people = cohort[
        cohort["package_id"].isin(package_filter)
        & cohort["gender_group"].isin(gender_filter)
        & cohort["project_youth_group"].isin(youth_filter)
    ].copy()
    if followup_filter == "Completed":
        people = people[people["followup_completed"].eq(1)]
    elif followup_filter == "Missing":
        people = people[people["followup_completed"].eq(0)]

    people_view = people[[
        "person_id", "package_id", "zone", "gender_group", "age_at_baseline",
        "project_youth_group", "baseline_work_status", "followup_completed",
        "in_paid_work_12m", "work_type_12m", "hours_week_12m",
        "monthly_earnings_cop_12m", "formal_contract_12m", "social_security_12m",
        "retained_6m", "provenance_class", "notes",
    ]].rename(columns={
        "person_id": "Person ID",
        "package_id": "Package",
        "zone": "Zone",
        "gender_group": "Gender group",
        "age_at_baseline": "Age",
        "project_youth_group": "Youth group",
        "baseline_work_status": "Baseline status",
        "followup_completed": "Follow-up completed",
        "in_paid_work_12m": "In paid work at 12m",
        "work_type_12m": "Work type at 12m",
        "hours_week_12m": "Hours/week",
        "monthly_earnings_cop_12m": "Monthly earnings (COP)",
        "formal_contract_12m": "Formal contract",
        "social_security_12m": "Social security",
        "retained_6m": "Retained 6 months",
        "provenance_class": "Provenance",
        "notes": "Notes",
    })
    st.dataframe(people_view, width="stretch", hide_index=True)
    st.caption(
        f"Showing {len(people_view):,} of {len(cohort):,} synthetic records. "
        "Blank 12-month fields for missing follow-up are intentional."
    )

    with st.expander("Cohort definition and replacement path", expanded=False):
        st.markdown(
            """
- **File:** `financial_layer/data/employment_cohort_synthetic.csv`.
- **Generator:** `financial_layer/build_employment_spine_synthetic.py` (seed-fixed, deterministic).
- **Eligibility:** every person is out of paid work at support entry (`in_paid_work_baseline = 0`).
- **Arms:** `supported` for a package cohort; `comparison` for the non-randomised comparison group.
- **Outcome:** paid work at the 12-month interview, whether employee or self-employed.
- **Missingness:** `in_paid_work_12m` is blank when `followup_completed = 0`; the work-type field is `unknown`.
- **Replacement:** keep the same columns, add a real source document and verification status, and record the actual follow-up dates. See `docs/COLOMBIA_MICRODATA_SEARCH_TERMS.md`.
"""
        )


st.title(":material/monitoring: Employment outcome & measurement")
st.caption(
    "Outcome-first decision support. The primary measure is paid work 12 months "
    "after support entry. Start with the person-level synthetic cohort, compare "
    "it with what the observed aggregates can support, then stress-test a fixed "
    "synthetic case."
)

data_mode = st.segmented_control(
    "Dataset",
    [
        "Synthetic baseline/endline cohort",
        "Observed source aggregates",
        "Fixed synthetic scenarios",
    ],
    default="Synthetic baseline/endline cohort",
    key="employment_data_mode",
)
if data_mode == "Synthetic baseline/endline cohort":
    _cohort_mode()
elif data_mode == "Observed source aggregates":
    _observed_mode()
else:
    _synthetic_mode()
