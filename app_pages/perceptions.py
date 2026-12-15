#!/usr/bin/env python
"""What people think — recorded voices against the semantic map, SISBEN and DANE.

Three comparisons, kept separate inside one page:

1. **Semantic map** — what the 65 records mention against the 14 controlled
   issues used by the verified-claims corpus. The programme's own topic tags
   are shown as a crosswalk, not treated as semantic-map labels.
2. **SISBEN** — sex, age and occupation against the weighted DNP SISBEN IV
   2022 municipal sample for Necoclí (registered, eligibility-targeted).
3. **General population** — a separate DANE 2026 municipal projection frame,
   never merged with SISBEN and never used as a representativeness denominator.

The page reports coverage and balance. It does not estimate prevalence,
representativeness, response rates or effects.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from file_fingerprint import fingerprint
import perception_analysis as pa

CREAM = "#ffffff"
INK = "#18282d"
TERRA = "#de627b"
OLIVE = "#527681"
BLUE = "#315d7e"
GRID = "#d2dadd"


# ── cached data bundle ───────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def _load_bundle(
    perc_fp: str, claims_fp: str, sisben_fp: str, population_fp: str,
    sessions_fp: str,
):
    """Load once per file version. The arguments are cache keys, not inputs."""
    del perc_fp, claims_fp, sisben_fp, population_fp, sessions_fp
    return (
        pa.load_perceptions(),
        pa.load_semantic_claims(),
        pa.load_sisben_reference(),
        pa.load_population_reference(),
        pa.load_attendance_context(),
    )


perc, claims, sisben, population, attendance = _load_bundle(
    fingerprint(pa.PERCEPTIONS_FILE),
    fingerprint(pa.CLAIMS_INDEX),
    fingerprint(pa.SISBEN_FILE),
    fingerprint(pa.POPULATION_FILE),
    fingerprint(pa.SESSIONS_FILE),
)
hits = pa.perception_issue_hits(perc)
stats = pa.coverage_stats(perc, claims, hits)
demo = pa.perception_demographics(perc)
sex_perc = demo["sex"].set_index("Group")["Share"]
sex_counts = demo["sex"].set_index("Group")["Records"]


# ── small helpers ────────────────────────────────────────────────────────────
def style_fig(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor=CREAM,
        plot_bgcolor=CREAM,
        font_color=INK,
        margin=dict(t=28, b=12, l=8, r=12),
        legend=dict(bgcolor="rgba(244,243,237,0.92)"),
    )
    if height:
        fig.update_layout(height=height)
    return fig


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def num(value: float) -> str:
    return f"{int(round(value)):,}"


# ── page header ──────────────────────────────────────────────────────────────
public_view = globals().get("PUBLIC_VIEW")
if not public_view:
    st.title(":material/record_voice_over: Listening · Perceptions")
    if st.button("Explore recorded accounts & time", icon=":material/record_voice_over:", key="listening_open_accounts"):
        st.session_state["listening_tabs"] = "Recorded accounts & time"
        st.rerun()
    st.caption(
        "The 65 recorded voices, compared with the programme's semantic map, the "
        "SISBEN reference and a separate DANE population projection for Necoclí. "
        "Coverage and balance — not representativeness."
    )

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**What this page does**")
            st.markdown(
                "- Compares the records with the **semantic map**: 14 controlled "
                "issues and 1,424 verified claims in Necoclí.\n"
                "- Compares their sex, age and occupation with the **SISBEN IV 2022** "
                "registered population for Necoclí.\n"
                "- Shows a **separate third frame**: the DANE 2026 general-population "
                "projection, never merged with SISBEN.\n"
                "- Shows where the layers disagree and where the records are silent."
            )
    with right:
        with st.container(border=True):
            st.markdown("**What it does not do**")
            st.markdown(
                "- No prevalence or representativeness claim against **any** "
                "reference frame: the records are purposive and all from Necoclí.\n"
                "- No response rate: 65 records against 977 attendances are "
                "different units.\n"
                "- No age gap score where bands do not align. DANE bands are cut to "
                "match, but the records remain purposive.\n"
                "- No causal, ROI or funding claim."
            )

women_records = int((perc["gender"] == "Women").sum())
women_share = women_records / len(perc) if len(perc) else 0.0

if not public_view:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Perception records", f"{stats['n_records']:,}",
              help="Individual records in raw/perceptions.json.")
    m2.metric("Zones represented", "1 of 3", "Necoclí only",
              help="Cartagena has one listening session and no perception records; "
                   "Bogotá has neither.")
    m3.metric("Programme topics", f"{stats['n_topics']}",
              help="Platform topics assigned by the programme, not the controlled "
                   "14-issue vocabulary.")
    m4.metric("Women recorded", pct(women_share),
              help=f"{women_records} of {len(perc)} records. This is a record share, "
                   "not a population share.")

    tab_semantic, tab_gov, tab_accounts = st.tabs([
        ":material/hub: Against the semantic map",
        ":material/public: Against government data",
        "Recorded accounts & time",
    ], key="listening_tabs", on_change="rerun")


    # ════════════════════════════════════════════════════════════════════════════
    # TAB 1 — semantic map
    # ════════════════════════════════════════════════════════════════════════════

def render_themes():
    st.subheader("Two layers, two vocabularies")
    st.markdown(
        "The semantic map indexes **1,424 verified claims in Necoclí** and "
        "assigns **1,326** of them to a controlled 14-issue vocabulary; 98 are "
        "unmapped. The perception layer holds **65 individual records** with "
        "**11 programme-assigned topics**. The two taxonomies overlap only "
        "partly, so the page shows the bridge, the emphasis difference and the "
        "record-level coverage separately. None of the three is a "
        "representativeness score."
    )

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**Semantic map**")
            st.markdown(
                f"**{stats['all_claims']:,}** verified claims · **14** controlled issues"
            )
            st.caption(
                f"{stats['zone_claims']:,} zoned Necoclí claims in this comparison; "
                f"{stats['mapped_claims']:,} map to the 14 issues, "
                f"{stats['unmapped_claims']} are unmapped. "
                f"{stats['unassigned_claims']} claims have no zone and "
                f"{stats['other_zone_claims']} are in other zones."
            )
    with right:
        with st.container(border=True):
            st.markdown("**Perception layer**")
            st.markdown(
                f"**{stats['n_records']}** records · **{stats['n_topics']}** programme topics"
            )
            st.caption(
                f"All Necoclí. {stats['n_direct_topics']} topics have a direct "
                f"semantic-map bridge, {stats['n_partial_topics']} are partial and "
                f"{stats['n_none_topics']} has no equivalent."
            )

    if stats["n_records_with_prompts"]:
        st.warning(
            f"{stats['n_records_with_prompts']} of {stats['n_records']} records "
            "contain the facilitator's questions inside the retos/oportunidades "
            "fields. The five standard prompts are removed before the text screen; "
            "the raw source is unchanged. The screen is a mention check, not an "
            "independent coding.",
            title="The raw text mixes interviewer and respondent",
            icon=":material/edit_note:",
        )

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Necoclí claims", f"{stats['zone_claims']:,}",
              help=f"{stats['mapped_claims']:,} mapped to the 14 issues; "
                   f"{stats['unmapped_claims']} unmapped.")
    s2.metric("Issues mentioned", f"{stats['n_issues_mentioned']} / 14",
              help="Lexical screen on cleaned text. "
                   + ("Never mentioned: " + ", ".join(stats["missing_issues"]) + "."
                      if stats["missing_issues"] else ""))
    s3.metric("Direct topic bridges", f"{stats['n_direct_topics']} / {stats['n_topics']}",
              help=f"{stats['n_direct_issues']} of 14 issues have a direct topic "
                   f"bridge. {stats['n_partial_topics']} topics are partial, "
                   f"{stats['n_none_topics']} none.")
    s4.metric("Records with prompts", f"{stats['n_records_with_prompts']} / {stats['n_records']}",
              help=f"{stats['n_prompt_free']} prompt-free records.")

    # ── 1 · topic bridge ────────────────────────────────────────────────────
    st.subheader("1 · Topic bridge — can the programme's topic be mapped to a semantic issue?")
    st.caption(
        "**Direct** = the two labels describe the same domain; a like-for-like "
        "claim count is shown. **Partial** = related but not the same construct, "
        "so no claim count is shown. **None** = no semantic-map equivalent. "
        "The bridge is an analyst's crosswalk, not a programme code."
    )
    bridge = pa.topic_bridge_table(perc, claims)
    c1, c2 = st.columns([1, 1.45])
    with c1:
        ordered = bridge.sort_values("records")
        colors = ordered["bridge"].map(
            {"Direct": TERRA, "Partial": OLIVE, "None": "#9a968a"}
        ).fillna("#9a968a")
        fig = go.Figure(go.Bar(
            x=ordered["records"], y=ordered["topic"], orientation="h",
            marker_color=colors,
            text=ordered["records"], textposition="outside",
            cliponaxis=False,
            customdata=list(zip(ordered["bridge"], ordered["issue_label"],
                                ordered["note"])),
            hovertemplate=(
                "<b>%{y}</b><br>%{x} records<br>"
                "%{customdata[0]} bridge · %{customdata[1]}<br>"
                "%{customdata[2]}<extra></extra>"
            ),
        ))
        fig.update_layout(
            xaxis=dict(title="perception records",
                       range=[0, max(bridge["records"].max() * 1.22, 1)]),
            yaxis=dict(title=""),
            height=380,
            showlegend=False,
        )
        st.plotly_chart(style_fig(fig), width="stretch",
                        alt="Perception records by programme topic, coloured by "
                            "direct, partial or no semantic-map bridge")
        st.caption("Terracotta = direct bridge · olive = partial · grey = none.")
    with c2:
        show = bridge.rename(columns={
            "topic": "Programme topic", "records": "Records",
            "record_share": "% of records", "issue_label": "Semantic issue",
            "claims": "Necoclí claims", "bridge": "Bridge",
        })
        show["% of records"] = (show["% of records"] * 100).round(1)
        st.dataframe(
            show[["Programme topic", "Records", "% of records",
                  "Semantic issue", "Necoclí claims", "Bridge"]],
            hide_index=True, width="stretch",
            column_config={
                "Records": st.column_config.NumberColumn(format="%d"),
                "% of records": st.column_config.NumberColumn(format="%.1f%%"),
                "Necoclí claims": st.column_config.NumberColumn(format="%d"),
            },
            alt="Programme topics with record counts and semantic-map bridge status",
        )
        st.caption(
            "Claim counts are shown only for direct bridges. "
            f"{stats['n_no_bridge_issues']} of 14 issues have no direct topic "
            "bridge, and a topic can be partially related to an issue without a "
            "like-for-like count. Topic labels are reproduced from the source "
            "export; issue labels use the semantic map's controlled wording. "
            "Rows are ordered by record count for reading, not ranked."
        )
    st.info(
        "The one record tagged **Gender equality and inclusion** does not "
        "contain a gender term after prompt removal, so the text screen finds "
        "no record for the Gender issue. The programme tag and the lexical "
        "screen disagree; both are shown, and neither is treated as ground truth.",
        icon=":material/label_off:",
    )

    # ── 2 · issue emphasis ──────────────────────────────────────────────────
    st.subheader("2 · Issue emphasis — what the documents stress vs what the records mention")
    st.caption(
        "Share of Necoclí claims in each issue (terracotta) and share of "
        "perception records whose cleaned text mentions the issue (blue). "
        "Claims carry one issue each; records can mention several, so record "
        "shares do not sum to 100%. The difference is an emphasis difference "
        "between two documentation layers, not a population gap."
    )
    emp = pa.issue_emphasis_table(perc, claims, hits)
    plot = emp.sort_values("claim_share", ascending=False)

    x_lines: list[float | None] = []
    y_lines: list[str | None] = []
    for row in plot.itertuples():
        x_lines += [row.claim_share * 100, row.record_share * 100, None]
        y_lines += [row.issue_label, row.issue_label, None]

    custom = list(zip(
        plot["claims"].astype(int),
        (plot["claim_share"] * 100).round(1),
        plot["records"].astype(int),
        (plot["record_share"] * 100).round(1),
        plot["diff_pp"].round(1),
        plot["direct_bridge"].map({True: "Yes", False: "No"}),
        plot["status"],
    ))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x_lines, y=y_lines, mode="lines",
        line=dict(color=GRID, width=2), hoverinfo="skip", showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=plot["claim_share"] * 100, y=plot["issue_label"], mode="markers",
        marker=dict(size=11, color=TERRA),
        name="Claims (semantic map)", customdata=custom,
        hovertemplate=(
            "<b>%{y}</b><br>Claims: %{customdata[0]:,} "
            "(%{customdata[1]:.1f}%)<br>Records: %{customdata[2]:,} "
            "(%{customdata[3]:.1f}%)<br>Difference: %{customdata[4]:+.1f} pp<br>"
            "Direct bridge: %{customdata[5]}<br>%{customdata[6]}<extra></extra>"
        ),
    ))
    fig.add_trace(go.Scatter(
        x=plot["record_share"] * 100, y=plot["issue_label"], mode="markers",
        marker=dict(size=12, color=BLUE, symbol="diamond"),
        name="Records mentioning (text screen)", customdata=custom,
        hovertemplate=(
            "<b>%{y}</b><br>Claims: %{customdata[0]:,} "
            "(%{customdata[1]:.1f}%)<br>Records: %{customdata[2]:,} "
            "(%{customdata[3]:.1f}%)<br>Difference: %{customdata[4]:+.1f} pp<br>"
            "Direct bridge: %{customdata[5]}<br>%{customdata[6]}<extra></extra>"
        ),
    ))
    fig.update_layout(
        xaxis=dict(title="share of layer (%)",
                   range=[0, max(plot["record_share"].max() * 100 * 1.08, 5)]),
        yaxis=dict(title="", autorange="reversed"),
        height=540,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    st.plotly_chart(style_fig(fig), width="stretch",
                    alt="Share of Necoclí claims and perception records by issue")

    show = emp.rename(columns={
        "issue_label": "Issue", "claims": "Claims", "claim_share": "Claims %",
        "records": "Records", "record_share": "Records %",
        "diff_pp": "Difference (pp)", "direct_bridge": "Direct bridge",
        "status": "Layers",
    })
    show["Claims %"] = (show["Claims %"] * 100).round(1)
    show["Records %"] = (show["Records %"] * 100).round(1)
    show["Direct bridge"] = show["Direct bridge"].map({True: "Yes", False: "No"})
    st.dataframe(
        show[["Issue", "Claims", "Claims %", "Records", "Records %",
              "Difference (pp)", "Direct bridge", "Layers"]],
        hide_index=True, width="stretch",
        column_config={
            "Claims": st.column_config.NumberColumn(format="%d"),
            "Claims %": st.column_config.NumberColumn(format="%.1f%%"),
            "Records": st.column_config.NumberColumn(format="%d"),
            "Records %": st.column_config.NumberColumn(format="%.1f%%"),
            "Difference (pp)": st.column_config.NumberColumn(format="%.1f"),
        },
        alt="Issue emphasis table with claim counts, record counts and differences",
    )
    st.caption(
        "Difference = record share − claim share. Positive means the issue is "
        "more prominent among the records; negative means it is more prominent "
        "in the document corpus. Claims are one issue each; records are "
        "multi-label. Three issues are document-only: Ethnicity, Health and "
        "Gender appear in the claims corpus but are never mentioned by these "
        "65 records. Rows are ordered by claim share for reading, not ranked "
        "by importance."
    )

    with st.container(border=True):
        st.markdown("**Read the biggest difference**")
        st.markdown(
            "Commercialisation is **11.2% of Necoclí claims** but **81.5% of "
            "records** mention a sales, price or market term. The interview "
            "guide explicitly asks about commercialisation, and many records "
            "describe micro-enterprises, so this is not a surprise. It is "
            "evidence that the two layers ask and code different things — not "
            "evidence that commercialisation matters more to the population."
        )

    # ── 3 · record coverage ─────────────────────────────────────────────────
    st.subheader("3 · Record coverage — how much of the semantic space does each record touch?")
    st.caption(
        f"Median **{stats['median_issues']:.0f}** issues per record "
        f"(range {stats['min_issues']}–{stats['max_issues']}, "
        f"{stats['n_zero_issue_records']} record"
        f"{'s' if stats['n_zero_issue_records'] != 1 else ''} with none). "
        "A cell is filled when the cleaned text contains at least one term for "
        "the issue. Rows are sorted by the number of issues mentioned; this is "
        "a display order, not a ranking."
    )

    c1, c2 = st.columns([1.65, 1])
    with c1:
        matrix = pa.record_issue_matrix(perc, hits)
        term_lookup = (
            hits.set_index(["record_id", "issue"])["matched_terms"].to_dict()
        )
        custom = [
            [
                f"matched: {term_lookup[(rid, issue)]}"
                if (rid, issue) in term_lookup else "not mentioned"
                for issue in matrix.columns
            ]
            for rid in matrix.index
        ]
        fig = go.Figure(go.Heatmap(
            z=matrix.values,
            x=[pa.ISSUE_LABELS[c] for c in matrix.columns],
            y=[f"#{i}" for i in matrix.index],
            colorscale=[[0.0, "#f3f6f7"], [1.0, TERRA]],
            showscale=False, xgap=2, ygap=1,
            customdata=custom,
            hovertemplate="Record %{y} · %{x}<br>%{customdata}<extra></extra>",
        ))
        ticks = [f"#{i}" for i in matrix.index]
        tickvals = ticks[::5]
        if ticks and ticks[-1] not in tickvals:
            tickvals.append(ticks[-1])
        fig.update_layout(
            xaxis=dict(tickangle=-35, tickfont=dict(size=10), title=""),
            yaxis=dict(autorange="reversed", title="",
                       tickmode="array", tickvals=tickvals, ticktext=tickvals,
                       tickfont=dict(size=9)),
            height=580,
            margin=dict(t=10, b=10, l=10, r=10),
        )
        st.plotly_chart(style_fig(fig), width="stretch",
                        alt="Binary matrix of 65 perception records by 14 semantic issues")
        st.caption(
            "Hover a cell for the matched terms. One row is one record; one "
            "column is one issue. Filled means mentioned, not endorsed, ranked "
            "or prioritised."
        )
    with c2:
        record_table = pa.record_coverage_table(perc, hits)
        dist = record_table["# issues"].value_counts().sort_index()
        fig = go.Figure(go.Bar(
            x=[str(i) for i in dist.index], y=dist.values,
            marker_color=TERRA, text=dist.values, textposition="outside",
            cliponaxis=False,
        ))
        fig.update_layout(
            title=dict(text="Records by number of issues mentioned",
                       font=dict(size=13)),
            xaxis=dict(title="issues mentioned per record"),
            yaxis=dict(title="records",
                       range=[0, max(dist.values) * 1.22 if len(dist) else 1]),
            height=280, showlegend=False,
            margin=dict(t=38, b=12, l=8, r=12),
        )
        st.plotly_chart(style_fig(fig), width="stretch",
                        alt="Distribution of perception records by number of issues mentioned")
        st.markdown(
            f"**{stats['n_issues_mentioned']} of 14** issues are mentioned by at "
            f"least one record. **{len(stats['missing_issues'])}** are never "
            "mentioned: " + ", ".join(stats["missing_issues"]) + "."
        )
        st.caption(
            "The screen is lexical. It does not measure salience, stance, "
            "priority or whether the respondent agreed with the term."
        )

    st.markdown("**All 65 records**")
    topics_options = sorted({t for ts in perc["topics"] for t in ts})
    st.dataframe(
        record_table,
        hide_index=True, width="stretch", height=340,
        column_config={
            "Record": st.column_config.NumberColumn(format="%d"),
            "Programme topics": st.column_config.MultiselectColumn(
                "Programme topics", options=topics_options, color="auto"),
            "Issues mentioned": st.column_config.MultiselectColumn(
                "Issues mentioned",
                options=[pa.ISSUE_LABELS[i] for i in pa.ISSUE_ORDER],
                color="auto"),
            "# issues": st.column_config.NumberColumn(format="%d"),
        },
        alt="Perception records with programme topics, issues mentioned and raw-text quality",
    )
    st.caption(
        "Sorted by the number of issues mentioned. That is a display order, not "
        "a quality or representativeness ranking. 'Raw text' flags whether the "
        "source field contains the facilitator's questions."
    )

    # ── record in focus ─────────────────────────────────────────────────────
    st.markdown("**Read one record**")
    labels = {
        r.record_id: f"#{r.record_id} · {r.gender} · {r.age} · {r.occupation}"
        for r in perc.itertuples()
    }
    selected = st.selectbox(
        "Record", options=perc["record_id"].tolist(),
        format_func=lambda i: labels.get(i, f"#{i}"),
        key="perception_record_focus",
    )
    row = perc.loc[perc["record_id"].eq(selected)].iloc[0]
    rec_hits = hits[hits["record_id"].eq(selected)]

    c1, c2 = st.columns([1, 1.55])
    with c1:
        st.markdown(f"**#{row.record_id}** · {row.gender} · {row.age} · {row.occupation}")
        st.caption(f"Zone: {row.zone} · Programme topics: {row.topics_text}")
        st.markdown("**Issues the text mentions**")
        if rec_hits.empty:
            st.info("No screen term matched this record's cleaned text.")
        else:
            for item in rec_hits.itertuples():
                st.markdown(f"- **{item.issue_label}** — `{item.matched_terms}`")
        st.caption(
            "Raw text: "
            + ("contains facilitator prompts." if row.had_prompts else "prompt-free.")
        )
        st.caption(
            "The source `name` field is never read into the analysis frame or "
            "shown. Free text is scrubbed against the known-name list."
        )
    with c2:
        st.markdown("**Challenges (retos)**")
        st.markdown(f"> {row.retos_clean or '—'}")
        st.markdown("**Opportunities (oportunidades)**")
        st.markdown(f"> {row.oportunidades_clean or '—'}")
        st.caption(
            "Questionnaire prompts are removed from the quoted text. The raw "
            "source field is unchanged."
        )
        if st.toggle("Show the raw field (prompts included)",
                     key="perception_show_raw"):
            st.text_area("Raw retos", row.retos_raw or "—", height=140,
                         disabled=True, key=f"raw_retos_{selected}")
            st.text_area("Raw oportunidades", row.oportunidades_raw or "—",
                         height=120, disabled=True,
                         key=f"raw_oportunidades_{selected}")

    with st.expander("Method, provenance and limits"):
        st.markdown(
            "**Semantic-map comparison**\n"
            f"- `analysis/embeddings/claims_index.csv` has **{stats['all_claims']:,}** "
            f"distinct claims. **{stats['zone_claims']:,}** are zoned to Necoclí; "
            f"**{stats['mapped_claims']:,}** map to the 14 issues and "
            f"**{stats['unmapped_claims']}** are unmapped and excluded from the "
            "issue comparison.\n"
            f"- **{stats['unassigned_claims']}** claims have no zone and "
            f"**{stats['other_zone_claims']}** are in Cartagena or Bogotá; both "
            "are excluded so the comparison is like-for-like with the "
            "Necoclí-only records.\n"
            "- The 1,424 zoned claims include **8 claims extracted from one "
            "perception record** (`source_endpoint = perceptions`, record 82). "
            "They are kept because the semantic map is the full corpus; "
            "excluding them would move 8 governance claims and would not change "
            "the direction of the governance difference.\n"
            "- Issue labels are a fixed mapping from free-text themes in "
            "`build_embeddings.py`, not clusters the data found. The same 14 "
            "labels drive `app_pages/thematic_map.py`.\n"
            "- The 11 topics are programme-assigned platform labels, not the "
            "semantic map's controlled issues. The crosswalk in "
            "`perception_analysis.py` is an analyst's judgement, with direct, "
            "partial and no-equivalent status.\n"
            "- The text screen is a transparent term match. It detects mention "
            "only. It does not measure salience, stance, priority or agreement. "
            "The interview guide asks about commercialisation, technology, "
            "training, challenges and opportunities, so the screen partly "
            "reflects what was asked.\n"
            f"- **{stats['n_records_with_prompts']} of {stats['n_records']}** "
            "records contain the facilitator's questions in the text fields. "
            "Five standard prompt strings are removed before the screen; "
            f"**{stats['n_residual_questions']}** cleaned records still contain "
            "a question mark. The raw fields are unchanged.\n"
            "- The 65 records are all Necoclí. There is no cross-zone "
            "comparison and no claim that Necoclí speaks for the other zones."
        )
        st.markdown(
            "**What is not claimed**\n"
            "- Not representative: the records are purposive, not a probability "
            "sample.\n"
            "- Not prevalence: a record share is not a population share.\n"
            "- Not a response rate: 65 records and 977 attendances are "
            "different units.\n"
            "- Not causal, not an impact estimate, not a funding recommendation.\n"
            "- No composite representativeness score."
        )


if not public_view or public_view == "Themes":
    with st.container() if public_view else tab_semantic:
        render_themes()


# ════════════════════════════════════════════════════════════════════════════
# TAB 2 — government data
# ════════════════════════════════════════════════════════════════════════════

def render_representation():
    st.subheader("Reference frame: SISBEN IV 2022, Necoclí")
    if not sisben:
        st.info("The SISBEN extract is not available in this checkout.")
    else:
        st.markdown(
            "The DNP SISBEN IV 2022 municipal sample is a probability sample of "
            "the **SISBEN-eligible population**, weighted by the expansion "
            "factor `fex`. It is not the general population. The default "
            "comparison is **adults 18+**, because the perception records are an "
            "adult listening sample."
        )
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**What the reference contains**")
                st.markdown(
                    f"- **{num(sisben['rows'])}** sample rows → "
                    f"**{num(sisben['weighted_people'])}** weighted people\n"
                    f"- **{num(sisben['weighted_adults'])}** weighted adults 18+\n"
                    f"- **{pct(sisben['under18_share'])}** of the weighted "
                    "population is under 18"
                )
        with right:
            with st.container(border=True):
                st.markdown("**What is like-for-like**")
                st.markdown(
                    "- **Sex:** yes against SISBEN adults, and separately against "
                    "DANE adults in the third frame.\n"
                    "- **Age:** no against SISBEN — the categories do not align, "
                    "so distributions are shown side by side with no gap score. "
                    "DANE bands can be cut to match; see the third frame.\n"
                    "- **Occupation:** no local reference; descriptive only."
                )

        reference = st.segmented_control(
            "Reference population",
            options=["Adults 18+", "All ages"],
            default="Adults 18+",
            key="perception_reference",
            help="Adults 18+ is the like-for-like sex comparison. All ages "
                 "shows the under-18 scope difference; it is not the default.",
        )
        if reference is None:
            reference = "Adults 18+"
        adult_view = reference == "Adults 18+"
        sex_ref = sisben["sex_adults"] if adult_view else sisben["sex_all"]
        age_ref = sisben["age_adults"] if adult_view else sisben["age_all"]
        ref_label = "SISBEN adults 18+" if adult_view else "SISBEN all ages"
        ref_weighted = (sisben["weighted_adults"] if adult_view
                        else sisben["weighted_people"])

        sex_ref_series = sex_ref.set_index("Group")["Share"]
        sex_ref_counts = sex_ref.set_index("Group")["Weighted"]
        women_gap = (sex_perc.get("Women", 0) - sex_ref_series.get("Women", 0)) * 100

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Women in the records", pct(sex_perc.get("Women", 0)))
        k2.metric(f"Women in {ref_label}", pct(sex_ref_series.get("Women", 0)))
        k3.metric("Difference", f"{women_gap:+.1f} pp",
                  help="Perception share minus SISBEN share for women. "
                       "No confidence interval: the records are not a "
                       "probability sample.")
        k4.metric("Weighted reference", num(ref_weighted),
                  help="People represented by the weighted SISBEN sample, "
                       "not a count of perception records.")

        # ── sex balance ────────────────────────────────────────────────────
        st.subheader("Sex — the one like-for-like balance check")
        c1, c2 = st.columns([1, 1])
        groups = ["Women", "Men"]
        with c1:
            fig = go.Figure()
            fig.add_trace(go.Bar(
                name="Perception records", x=groups,
                y=[sex_perc.get(g, 0) * 100 for g in groups],
                marker_color=TERRA,
                text=[pct(sex_perc.get(g, 0)) for g in groups],
                textposition="outside", cliponaxis=False,
                customdata=[[int(sex_counts.get(g, 0))] for g in groups],
                hovertemplate=("%{x}: %{y:.1f}% "
                               "(%{customdata[0]:,} records)<extra></extra>"),
            ))
            fig.add_trace(go.Bar(
                name=ref_label, x=groups,
                y=[sex_ref_series.get(g, 0) * 100 for g in groups],
                marker_color=OLIVE,
                text=[pct(sex_ref_series.get(g, 0)) for g in groups],
                textposition="outside", cliponaxis=False,
                customdata=[[float(sex_ref_counts.get(g, 0))] for g in groups],
                hovertemplate=("%{x}: %{y:.1f}% "
                               "(%{customdata[0]:,.0f} weighted people)"
                               "<extra></extra>"),
            ))
            fig.update_layout(
                barmode="group",
                yaxis=dict(title="share (%)", range=[0, 100]),
                xaxis=dict(title=""),
                height=340,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                margin=dict(t=42, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="Perception records and SISBEN reference by sex")
        with c2:
            sex_table = pd.DataFrame({
                "Group": groups,
                "Perception records": [int(sex_counts.get(g, 0)) for g in groups],
                "Perception %": [sex_perc.get(g, 0) * 100 for g in groups],
                "SISBEN weighted": [float(sex_ref_counts.get(g, 0)) for g in groups],
                "SISBEN %": [sex_ref_series.get(g, 0) * 100 for g in groups],
            })
            sex_table["Difference (pp)"] = (
                sex_table["Perception %"] - sex_table["SISBEN %"]
            )
            st.dataframe(
                sex_table, hide_index=True, width="stretch",
                column_config={
                    "Perception records": st.column_config.NumberColumn(format="%d"),
                    "Perception %": st.column_config.NumberColumn(format="%.1f%%"),
                    "SISBEN weighted": st.column_config.NumberColumn(format="%,.0f"),
                    "SISBEN %": st.column_config.NumberColumn(format="%.1f%%"),
                    "Difference (pp)": st.column_config.NumberColumn(format="%.1f"),
                },
                alt="Sex balance table: perception records versus SISBEN",
            )
            st.caption(
                "Difference = perception share − SISBEN share. Positive means a "
                "higher share among the records. No confidence interval or "
                "significance test: the records are not a probability sample, so "
                "a sampling-error interval would mislead."
            )

        # ── age ────────────────────────────────────────────────────────────
        st.subheader("Age — direction only, no gap score")
        age_perc = demo["age"].copy()
        age_perc = age_perc[age_perc["Group"].ne("Not recorded")]
        age_ref_plot = age_ref.copy()
        x_max = max(
            age_perc["Share"].max() * 100 if len(age_perc) else 0,
            age_ref_plot["Share"].max() * 100 if len(age_ref_plot) else 0,
        ) * 1.38

        c1, c2 = st.columns(2)
        with c1:
            fig = go.Figure(go.Bar(
                x=age_perc["Share"] * 100, y=age_perc["Group"], orientation="h",
                marker_color=TERRA,
                text=[f"{n} ({pct(s)})" for n, s in
                      zip(age_perc["Records"], age_perc["Share"])],
                textposition="outside", cliponaxis=False,
            ))
            fig.update_layout(
                title=dict(text="Perception records (n=65)", font=dict(size=13)),
                xaxis=dict(title="share of records (%)", range=[0, x_max]),
                yaxis=dict(title="", autorange="reversed"),
                height=340, showlegend=False,
                margin=dict(t=38, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="Perception records by recorded age group")
        with c2:
            fig = go.Figure(go.Bar(
                x=age_ref_plot["Share"] * 100, y=age_ref_plot["Band"],
                orientation="h", marker_color=OLIVE,
                text=[f"{w:,.0f} ({pct(s)})" for w, s in
                      zip(age_ref_plot["Weighted"], age_ref_plot["Share"])],
                textposition="outside", cliponaxis=False,
            ))
            fig.update_layout(
                title=dict(text=f"{ref_label} (weighted)", font=dict(size=13)),
                xaxis=dict(title="share of reference (%)", range=[0, x_max]),
                yaxis=dict(title="", autorange="reversed"),
                height=340, showlegend=False,
                margin=dict(t=38, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="SISBEN reference by official age band")

        bands_note = (
            "18–28, 29–59 and 60+" if adult_view
            else "0–5, 6–11, 12–17, 18–28, 29–59 and 60+"
        )
        st.warning(
            "The perception groups (under 20, 20–29, 30–39, 40–49, 50–65, over "
            f"65) do not match the SISBEN bands ({bands_note}). Age 29 sits in "
            "different groups; 50–65 straddles two SISBEN bands; 'over 65' "
            "excludes 60–65. The page therefore reports no age gap score and no "
            "composite representativeness score.",
            title="Age is not like-for-like",
            icon=":material/warning:",
        )
        if adult_view:
            under30_records = int(age_perc.loc[
                age_perc["Group"].isin(["Under 20", "20–29"]), "Records"
            ].sum())
            under30_share = under30_records / len(perc) if len(perc) else 0.0
            ref_index = age_ref.set_index("Band")["Share"]
            sisben_18_28 = float(ref_index.get("18–28", 0.0))
            st.markdown(
                f"- **Under 30 (approximate):** {under30_records} records "
                f"({pct(under30_share)}) versus **{pct(sisben_18_28)}** of "
                "SISBEN adults aged 18–28. The comparison is approximate in "
                "both directions: the perception bands include under-20 and age "
                "29, which SISBEN splits differently.\n"
                "- **Under 18 is a scope difference, not a bias to weight away:** "
                f"**{pct(sisben['under18_share'])}** of the weighted SISBEN "
                "population is under 18; the perception layer is an adult "
                "listening sample."
            )
        else:
            st.markdown(
                f"- **Scope difference:** **{pct(sisben['under18_share'])}** of "
                "the weighted SISBEN population is under 18. The perception "
                "layer is an adult listening sample, so the all-ages reference "
                "cannot be like-for-like.\n"
                "- The all-ages view is shown for transparency; it makes the "
                "age mismatch larger, not smaller."
            )

        # ── occupation ─────────────────────────────────────────────────────
        st.subheader("Occupation — descriptive only")
        c1, c2 = st.columns([1.1, 1])
        occ = demo["occupation"].sort_values("Records")
        with c1:
            fig = go.Figure(go.Bar(
                x=occ["Records"], y=occ["Group"], orientation="h",
                marker_color=TERRA,
                text=[f"{n} ({pct(s)})" for n, s in
                      zip(occ["Records"], occ["Share"])],
                textposition="outside", cliponaxis=False,
            ))
            fig.update_layout(
                xaxis=dict(title="perception records",
                           range=[0, max(occ["Records"].max() * 1.45, 1)]),
                yaxis=dict(title=""),
                height=340, showlegend=False,
                margin=dict(t=12, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="Perception records by recorded occupation")
        with c2:
            with st.container(border=True):
                st.markdown("**No local reference frame**")
                st.markdown(
                    "The SISBEN extract does not carry a comparable occupation "
                    "variable. These are programme categories, not labour-market "
                    "shares. They describe who was recorded, not the occupational "
                    "structure of Necoclí."
                )
                st.caption(
                    "Missing occupation: 1 record. Categories are reported as "
                    "the programme recorded them."
                )

        # ── where the records sit ──────────────────────────────────────────
        st.subheader("Where the records sit")
        if attendance:
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("Necoclí listening sessions", f"{attendance['necocli_sessions']:,}")
            a2.metric("Recorded attendances", f"{attendance['necocli_attendances']:,}",
                      help="Not unique people: the same person can attend more "
                           "than one session.")
            a3.metric("Perception records", f"{stats['n_records']:,}")
            ratio = (attendance["necocli_attendances"] / stats["n_records"]
                     if stats["n_records"] else 0)
            a4.metric("Attendances per record", f"{ratio:.1f}",
                      help="65 records against 977 attendances. Different units; "
                           "this is not a response rate.")

            zones = attendance["by_zone"].copy()
            zone_counts = demo["zone"].set_index("Group")["Records"]
            zones["Perception records"] = (
                zones["Zone"].map(zone_counts).fillna(0).astype(int)
            )
            zones = zones.rename(columns={"Sessions": "Listening sessions"})
            # Show all three programme zones plus the unzoned row. Bogotá has
            # no listening session in this export; the zero row makes that
            # documented absence visible instead of only stating it in a caption.
            order = ["Necoclí", "Cartagena", "Bogotá", "No zone"]
            zones = zones.set_index("Zone").reindex(order).fillna(0).reset_index()
            for col in ("Listening sessions", "With attendance total",
                        "Recorded attendances", "Perception records"):
                zones[col] = zones[col].astype(int)
            totals = pd.DataFrame([{
                "Zone": "All zones",
                "Listening sessions": attendance["sessions"],
                "With attendance total": attendance["with_attendance"],
                "Recorded attendances": attendance["attendances"],
                "Perception records": stats["n_records"],
            }])
            zones = pd.concat([zones, totals], ignore_index=True)
            st.dataframe(
                zones, hide_index=True, width="stretch",
                column_config={
                    "Listening sessions": st.column_config.NumberColumn(format="%d"),
                    "With attendance total": st.column_config.NumberColumn(format="%d"),
                    "Recorded attendances": st.column_config.NumberColumn(format="%,d"),
                    "Perception records": st.column_config.NumberColumn(format="%d"),
                },
                alt="Listening sessions, attendances and perception records by zone",
            )
            st.caption(
                "Cartagena's one session recorded 437 attendances but no "
                "individual perception records. Bogotá has no listening session "
                "in this export. Documented absence is not evidence that nothing "
                "is happening there."
            )

        with st.expander("SISBEN and perception — definition, limits and provenance"):
            st.markdown(
                "**SISBEN reference**\n"
                "- DNP **SISBEN IV 2022** municipal sample, Necoclí "
                "(`cod_mpio = 5490`), weighted by the expansion factor `fex`. "
                f"**{num(sisben['rows'])}** sample rows represent "
                f"**{num(sisben['weighted_people'])}** people; "
                f"**{num(sisben['weighted_adults'])}** are adults 18+.\n"
                "- Sex uses `per001`; age uses `per002` and the official bands: "
                "1 = 0–5, 2 = 6–11, 3 = 12–17, 4 = 18–28, 5 = 29–59, "
                "6 = 60+.\n"
                "- SISBEN covers the **SISBEN-eligible population**, not the "
                "general population. The DANE 2026 municipal projection is shown "
                "as a separate third frame below; it is not used as a SISBEN "
                "denominator, and the two are not averaged.\n"
                "- The sample design has a 95% confidence level and 5% relative "
                "error, but the perception records are not a probability sample, "
                "so no sampling-error interval is attached to the gaps."
            )
            st.markdown(
                "**Perception sample**\n"
                "- **65 records**, all Necoclí, all recorded by session "
                "facilitators. Purposive, not a probability sample.\n"
                "- **81 Necoclí listening sessions** and **977 recorded "
                "attendances**. Attendances are not unique people. "
                "65 records against 977 attendances is a traceability ratio, "
                "not a response rate.\n"
                "- **Sex:** 52 women, 13 men. **Age** as recorded: under 20 = 2, "
                "20–29 = 10, 30–39 = 15, 40–49 = 14, 50–65 = 20, over 65 = 4.\n"
                "- **Occupation:** 6 recorded categories plus 1 missing; no "
                "reference frame.\n"
                "- The individual `network` field is empty on all 65 records; "
                "network is available only at session level, so network-level "
                "balance cannot be computed."
            )
            st.markdown(
                "**What would change the answer**\n"
                "- A probability sample of the reference population, or a "
                "stated quota frame with known inclusion probabilities.\n"
                "- A census count at the time of fieldwork (the DANE series is "
                "a projection from CNPV 2018, not a count).\n"
                "- Birth year collected with privacy safeguards, so age bands "
                "can be harmonised.\n"
                "- A de-identified attendee key to separate reach from records "
                "and estimate a response rate.\n"
                "- A consistent zone and network field on every individual "
                "record."
            )

    # ── third frame: DANE general population ────────────────────────────────
    # Deliberately outside the SISBEN branch: this frame is independent and
    # must render even if the SISBEN extract is absent.
    st.divider()
    st.subheader("Third frame — general population (DANE 2026 projection)")
    st.caption(
        "Kept separate from SISBEN on purpose. SISBEN covers registered, "
        "eligibility-targeted households. The DANE municipal projection "
        "estimates the resident population from CNPV 2018. Neither is the "
        "listening sample, and neither is used as a representativeness "
        "denominator."
    )
    if not population:
        st.info("The DANE population reference is not available in this checkout.")
    else:
        women_dane = population["women_adult_share"] * 100
        women_records = sex_perc.get("Women", 0) * 100
        dane_gap = women_records - women_dane

        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Necoclí population 2026", num(population["total"]),
                  help="DANE projection, Total area, 2026. Not a census count.")
        p2.metric("Adults 18+", num(population["adults_18plus"]),
                  help=f"{pct(population['adult_share'])} of the projected "
                       "population. Children are outside the listening frame.")
        p3.metric("Women, adults 18+", pct(population["women_adult_share"]),
                  help=f"{num(population['women_adults'])} projected women "
                       "aged 18+.")
        p4.metric("Difference vs records", f"{dane_gap:+.1f} pp",
                  help="Perception share of women minus the DANE adult share. "
                       "Descriptive only: the records are not a probability "
                       "sample, so no confidence interval is attached.")

        # ── sex across the three frames ─────────────────────────────────────
        st.markdown("**Sex — the same check, three frames**")
        dane_sex = population["sex_adults"].set_index("Group")
        sisben_sex = (sisben["sex_adults"].set_index("Group")["Share"]
                      if sisben else pd.Series(dtype=float))
        sex_rows = []
        for group in ("Women", "Men"):
            sex_rows.append({
                "Group": group,
                "Perception records": int(sex_counts.get(group, 0)),
                "Perception %": sex_perc.get(group, 0) * 100,
                "SISBEN adults %": (sisben_sex.get(group, float("nan")) * 100
                                    if sisben else None),
                "DANE adults %": float(dane_sex.loc[group, "Share"]) * 100,
                "DANE adults (people)": float(dane_sex.loc[group, "People"]),
            })
        three_frame = pd.DataFrame(sex_rows)
        st.dataframe(
            three_frame, hide_index=True, width="stretch",
            column_config={
                "Perception records": st.column_config.NumberColumn(format="%d"),
                "Perception %": st.column_config.NumberColumn(format="%.1f%%"),
                "SISBEN adults %": st.column_config.NumberColumn(format="%.1f%%"),
                "DANE adults %": st.column_config.NumberColumn(format="%.1f%%"),
                "DANE adults (people)": st.column_config.NumberColumn(format="%,.0f"),
            },
            alt="Sex shares across perception records, SISBEN adults and DANE adults",
        )
        st.caption(
            "SISBEN uses the weighted expansion factor `fex`; DANE uses "
            "projected people. The two government columns are not two estimates "
            "of the same quantity: one is the registered/eligible population, "
            "the other is the resident population. They are shown side by side, "
            "not averaged or combined."
        )

        # ── age: bands cut to match ─────────────────────────────────────────
        st.markdown("**Age — bands cut to match, still no gap score**")
        age_perc = demo["age"][demo["age"]["Group"].ne("Not recorded")].copy()
        label_map = {
            "18-19": "Under 20", "20-29": "20–29", "30-39": "30–39",
            "40-49": "40–49", "50-65": "50–65", "over 65": "Over 65",
        }
        age_pop = population["age_adults"].copy()
        age_pop["Group"] = age_pop["Band"].map(label_map)
        age_pop = age_pop.set_index("Group").reindex(age_perc["Group"]).reset_index()

        x_max = max(
            age_perc["Share"].max() * 100 if len(age_perc) else 0,
            age_pop["Share"].max() * 100 if len(age_pop) else 0,
        ) * 1.38
        c1, c2 = st.columns(2)
        with c1:
            fig = go.Figure(go.Bar(
                x=age_perc["Share"] * 100, y=age_perc["Group"],
                orientation="h", marker_color=TERRA,
                text=[f"{n} ({pct(s)})" for n, s in
                      zip(age_perc["Records"], age_perc["Share"])],
                textposition="outside", cliponaxis=False,
            ))
            fig.update_layout(
                title=dict(text=f"Perception records (n={len(perc)})",
                           font=dict(size=13)),
                xaxis=dict(title="share of records (%)", range=[0, x_max]),
                yaxis=dict(title="", autorange="reversed"),
                height=340, showlegend=False,
                margin=dict(t=38, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="Perception records by recorded age group")
        with c2:
            fig = go.Figure(go.Bar(
                x=age_pop["Share"] * 100, y=age_pop["Group"],
                orientation="h", marker_color=BLUE,
                text=[f"{w:,.0f} ({pct(s)})" for w, s in
                      zip(age_pop["People"], age_pop["Share"])],
                textposition="outside", cliponaxis=False,
            ))
            fig.update_layout(
                title=dict(text="DANE 2026 adults 18+ (projected)",
                           font=dict(size=13)),
                xaxis=dict(title="share of DANE adults (%)", range=[0, x_max]),
                yaxis=dict(title="", autorange="reversed"),
                height=340, showlegend=False,
                margin=dict(t=38, b=12, l=8, r=12),
            )
            st.plotly_chart(style_fig(fig), width="stretch",
                            alt="DANE projected adults by the same age groups")

        age_table = pd.DataFrame({
            "Age group": age_perc["Group"].tolist(),
            "Perception records": age_perc["Records"].astype(int).tolist(),
            "Perception %": (age_perc["Share"] * 100).round(1).tolist(),
            "DANE adults": age_pop["People"].astype(int).tolist(),
            "DANE %": (age_pop["Share"] * 100).round(1).tolist(),
        })
        age_table = pd.concat([
            age_table,
            pd.DataFrame([{
                "Age group": "All",
                "Perception records": int(len(perc)),
                "Perception %": 100.0,
                "DANE adults": int(population["adults_18plus"]),
                "DANE %": 100.0,
            }]),
        ], ignore_index=True)
        st.dataframe(
            age_table, hide_index=True, width="stretch",
            column_config={
                "Perception records": st.column_config.NumberColumn(format="%d"),
                "Perception %": st.column_config.NumberColumn(format="%.1f%%"),
                "DANE adults": st.column_config.NumberColumn(format="%,d"),
                "DANE %": st.column_config.NumberColumn(format="%.1f%%"),
            },
            alt="Age distribution: perception records versus DANE projected adults",
        )

        under30_records = int(age_perc.loc[
            age_perc["Group"].isin(["Under 20", "20–29"]), "Records"
        ].sum())
        under30_share = under30_records / len(perc) if len(perc) else 0.0
        dane_under30 = float(age_pop.loc[
            age_pop["Group"].isin(["Under 20", "20–29"]), "Share"
        ].sum())
        st.markdown(
            f"- **Sex:** women are **{pct(sex_perc.get('Women', 0))}** of the "
            f"records, **{pct(population['women_adult_share'])}** of DANE "
            f"adults 18+"
            + (f" and **{pct(sisben_sex.get('Women', 0))}** of SISBEN adults"
               if sisben else "")
            + ". The record share is far higher; this is a composition "
            "difference, not a population estimate.\n"
            f"- **Age shape:** **{pct(under30_share)}** of records are under 30 "
            f"({under30_records} of {len(perc)}) versus "
            f"**{pct(dane_under30)}** of DANE adults aged 18–29. The records "
            "skew older. With 65 purposive records this is not an estimated "
            "population gap."
        )
        st.info(
            "DANE bands were cut to match the recorded age groups, so unlike "
            "SISBEN the age axes align. The first band is 18–19 in DANE but "
            "'under 20' in the records, which may include a few 15–17 "
            "year-olds. The projection is a model based on CNPV 2018, not a "
            "census count. No confidence interval or gap score is attached.",
            icon=":material/info:",
        )

        with st.expander("DANE frame — method, provenance and limits"):
            st.markdown(
                "**Source and cut**\n"
                "- DANE, *Proyecciones de Población y Estudios Demográficos "
                "(PPED)*, municipal series 2018–2042 by area, sex and single "
                "age, based on CNPV 2018. Workbook "
                "`PPED-AreaSexoEdadMun-2018-2042_VP.xlsx`, updated 30 July 2025.\n"
                "- Municipal code **05490 (Necoclí)**, year **2026**, area "
                "**Total** (Cabecera + Centros Poblados y Rural Disperso).\n"
                f"- **{num(population['total'])}** projected people; "
                f"**{num(population['adults_18plus'])}** aged 18+ "
                f"({pct(population['adult_share'])}); "
                f"**{pct(population['women_adult_share'])}** of adults are women.\n"
                "- The 131 MB source workbook is not tracked in git. "
                "`build_population_reference.py` rebuilds the two small tracked "
                "CSVs: `dane_population_reference.csv` and "
                "`dane_population_reference_summary.csv`.\n"
                "- The extractor checks that the 101 single-age columns sum to "
                "each sex total and that male + female equals the row total for "
                "all 750 municipality-year-area rows.\n"
            )
            st.markdown(
                "**What this frame can and cannot say**\n"
                "- It can say how a recorded group compares with the projected "
                "resident population on sex and on the age groups that were cut "
                "to match.\n"
                "- It cannot say the records are representative, that a share is "
                "a prevalence, or that the DANE and SISBEN figures estimate the "
                "same quantity.\n"
                "- Municipal projections carry model error and are not a census "
                "count. That error is not quantified on this page.\n"
                "- SISBEN registration and DANE residence are different "
                "definitions. A person can be in one frame and not the other, so "
                "the two government columns should not be averaged, differenced "
                "against each other, or treated as bounds around a true value."
            )


if not public_view or public_view == "Representation":
    with st.container() if public_view else tab_gov:
        render_representation()


# ── footer provenance ───────────────────────────────────────────────────────
if not public_view:
    st.divider()
    st.caption(
        "Sources: `raw/perceptions.json` · `analysis/embeddings/claims_index.csv` · "
        "`raw/colombia_search/uraba/sisben_personas_uraba.csv` · "
        "`raw/colombia_search/benchmarks/dane_population_reference.csv` · "
        "`raw/session-listenings.json`. Fingerprints: "
        f"perceptions `{fingerprint(pa.PERCEPTIONS_FILE)}`, "
        f"claims `{fingerprint(pa.CLAIMS_INDEX)}`, "
        f"SISBEN `{fingerprint(pa.SISBEN_FILE)}`, "
        f"DANE `{fingerprint(pa.POPULATION_FILE)}`, "
        f"sessions `{fingerprint(pa.SESSIONS_FILE)}`. Read-only; no model writes."
    )


    # Preserve the original semantic and reference-frame analyses; add account exploration.
if not public_view:
    with tab_accounts:
        if tab_accounts.open:
            import runpy
            from pathlib import Path
            runpy.run_path(str(Path(__file__).resolve().parent / "listening.py"), init_globals={"EMBEDDED": True})
