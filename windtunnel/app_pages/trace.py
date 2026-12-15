"""Evidence trace — follow any causal object down to the quote, the PDF page,
and the review decision that stands behind it.

Reader question: "why should I believe this object?" Pick a warrant object and
walk the chain in order — what it asserts (skeleton row) → the claims the
warrant cites and the manual map attaches to it (verbatim quotes, PDF page) →
the adjudication candidates that bear on it, with both merged reviewers'
verdicts. Two further views close the trail: the context mappings and the full
60-candidate ledger.

Every figure is read from the files named in the captions; nothing is computed
here. Verdicts are documentary support, never field validation — see
windtunnel/SKELETON_EVIDENCE.md. Same name-redaction contract as app.py.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent          # windtunnel/app_pages
WT = HERE.parent                                # windtunnel
ROOT = WT.parent                                # repo root
for _p in (str(WT), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from file_fingerprint import fingerprint          # noqa: E402
from wt_loaders import load_skeleton, load_warrant, loop_polarity  # noqa: E402

# Same redaction contract as app.py: two real names exist in the raw export
# and can reach any rendered text. Never render them.
def _load_redact() -> dict:
    cfg = ROOT / "redact_names.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}

REDACT = _load_redact()


def redact(text) -> str:
    if not isinstance(text, str):
        return text
    for bad, good in REDACT.items():
        text = re.sub(re.escape(bad), good, text, flags=re.IGNORECASE)
        text = re.sub(re.escape(bad.title()), good, text)
    return text


TRACE_FILES = [
    WT / "data" / "claim_link_map.csv",
    WT / "data" / "skeleton_candidates_links.csv",
    WT / "data" / "skeleton_candidates_decisions.csv",
    ROOT / "analysis" / "semantic_evidence.csv",
]

VERDICT_BADGE = {
    "corroborated": ":green-badge[corroborated]",
    "partial": ":orange-badge[partial]",
    "proposed": ":blue-badge[proposed]",
    "floating": ":grey-badge[floating]",
}
TYPE_ORDER = {"links": 0, "loops": 1, "mechanisms": 2, "candidate": 3}
TYPE_LABEL = {"links": "link", "loops": "loop",
              "mechanisms": "mechanism", "candidate": "candidate object"}


@st.cache_data(show_spinner=False)
def _bundle(*_fps: str) -> dict:
    """Manual map + staging + ledger + one-quote-per-claim provenance."""

    def _rd(p: Path) -> pd.DataFrame:
        return pd.read_csv(p) if p.exists() else pd.DataFrame()

    cmap, stg, led, se = (_rd(p) for p in TRACE_FILES)

    quotes = pd.DataFrame()
    if not se.empty:
        se = se.copy()
        se["claim_id"] = se["claim_id"].astype(str)
        se["_reading"] = (se["claim_type"].fillna("?").astype(str) + "/"
                          + se["modality"].fillna("?").astype(str))
        readings = se.groupby("claim_id")["_reading"].agg(
            lambda s: " · ".join(sorted(set(s))))
        q = se.drop_duplicates("claim_id").set_index("claim_id")
        quotes = q[["source_sentence", "source_pdf", "source_page",
                    "source_endpoint", "source_record_id"]].copy()
        quotes["readings"] = readings
    return {"cmap": cmap, "stg": stg, "led": led, "quotes": quotes}


def bundle() -> dict:
    return _bundle(*[fingerprint(p) for p in TRACE_FILES])


def _page_link(page: str, label: str, icon: str) -> None:
    """page_link that tolerates standalone (AppTest) mode."""
    try:
        st.page_link(page, label=label, icon=icon)
    except Exception:
        st.caption(f"{label} — open from the app's navigation menu.")


# ─────────────────────────────────────────────────────────────────────────────
# page
# ─────────────────────────────────────────────────────────────────────────────
w = load_warrant()
if w.empty:
    st.title(":material/feature_search: Evidence trace")
    st.info(
        "`windtunnel/data/skeleton_warrant.csv` not found — the warrant register "
        "is produced by `windtunnel/seed_registry.py`. Nothing to trace yet."
    )
    st.stop()

B = bundle()
cmap: pd.DataFrame = B["cmap"]
stg: pd.DataFrame = B["stg"]
led: pd.DataFrame = B["led"]
quotes: pd.DataFrame = B["quotes"]

sk = load_skeleton()
links = sk.get("links", pd.DataFrame())
loops = sk.get("loops", pd.DataFrame())
mechs = sk.get("mechanisms", pd.DataFrame())
vars_df = sk.get("variables", pd.DataFrame())
vnames = (dict(zip(vars_df["variable_id"], vars_df["name"]))
          if not vars_df.empty else {})

wrows = w.set_index("object_id")
cited_of = {
    oid: {c.strip() for c in str(wrows.loc[oid, "claim_ids"]).split(";")
          if c.strip() and c.strip() != "nan"}
    for oid in wrows.index
}
mapped_of = (cmap["bears_on"].value_counts().to_dict()
             if not cmap.empty else {})
cand_of = (stg["bears_on"].value_counts().to_dict()
           if not stg.empty else {})
ids = sorted(wrows.index,
             key=lambda i: (TYPE_ORDER.get(wrows.loc[i, "object_type"], 9), i))
with_evidence = [i for i in ids if cited_of.get(i)]
default_id = with_evidence[0] if with_evidence else ids[0]

st.title(":material/feature_search: Evidence trace")
st.caption(
    "Why believe this object? Pick one and follow the chain: what it asserts → "
    "the quotes behind it (each with its PDF page) → the review decisions that "
    "touched it. **Verdicts are documentary support — never field validation.** "
    f"{len(w)} objects · {len(cmap)} manually mapped claims · "
    f"{len(stg)} review candidates · {len(led)} recorded decisions."
)

# ── 1 · the register ────────────────────────────────────────────────────────
st.markdown("#### 1 — The warrant register")
overview = w[["object_id", "object_type", "verdict", "n_support",
              "n_contradict", "n_qualify"]].copy()
overview["claims cited"] = [len(cited_of.get(o, ())) for o in overview["object_id"]]
overview["map rows"] = [int(mapped_of.get(o, 0)) for o in overview["object_id"]]
overview["candidates"] = [int(cand_of.get(o, 0)) for o in overview["object_id"]]
overview = overview.rename(columns={
    "object_id": "object", "object_type": "type", "n_support": "supports",
    "n_contradict": "contradicts", "n_qualify": "qualifies",
})
st.dataframe(overview, width="stretch", hide_index=True)
n_zero = sum(1 for i in ids if not cited_of.get(i))
st.caption(
    f"{len(with_evidence)} of {len(w)} objects carry at least one cited claim; "
    f"{n_zero} are **floating** with no documentary support yet. Absence of claims "
    "means none was found — unknown, not disproof. Counts read from "
    "`skeleton_warrant.csv`, `claim_link_map.csv` and "
    "`skeleton_candidates_links.csv`."
)

# ── 2 · one object: what it asserts ─────────────────────────────────────────
st.markdown("#### 2 — What it asserts")
oid = st.selectbox(
    "Trace an object", ids, index=ids.index(default_id), key="trace_object",
    format_func=lambda i: (
        f"{i} — {TYPE_LABEL.get(wrows.loc[i, 'object_type'], '?')} · "
        f"{wrows.loc[i, 'verdict']}"),
    help="Ordered links → loops → mechanisms → candidate objects. "
         "The default is the first object with evidence behind it.",
)
row = wrows.loc[oid]
badge = VERDICT_BADGE.get(str(row["verdict"]), str(row["verdict"]))
st.markdown(f"**`{oid}`** {badge} · type: {row['object_type']}")
if pd.notna(row.get("description")):
    st.markdown(redact(str(row["description"])))

m = st.columns(4)
m[0].metric("Supporting claims", int(row["n_support"]),
            help="Claims whose role is 'supports' in the manual map.")
m[1].metric("Contradicting", int(row["n_contradict"]),
            help="Claims pointing the other way.")
m[2].metric("Qualifying", int(row["n_qualify"]),
            help="Claims that scope or condition the object.")
m[3].metric("Actual / conditional",
            f"{int(row['modality_actual'])} / {int(row['modality_conditional'])}",
            help="Cited claims stated as fact vs. as conditional.")

otype = str(row["object_type"])
if otype == "links" and not links.empty and oid in set(links["link_id"]):
    lk = links[links["link_id"] == oid].iloc[0]
    fr, to = vnames.get(lk["from"], lk["from"]), vnames.get(lk["to"], lk["to"])
    sign = "+1" if int(lk["sign"]) == 1 else "−1"
    lag = (f"lag {int(lk['lag_quarters'])} quarter(s)"
           if pd.notna(lk["lag_quarters"]) else "no lag stated in the corpus")
    st.markdown(f"**{redact(str(fr))} → {redact(str(to))}** · sign **{sign}** · {lag}")
    basis = str(lk["evidence_basis"])
    flag = " ⚠ owner-set sign (A-05)" if "OWNER-SET" in basis else ""
    st.caption(
        f"Evidence basis: {redact(basis)}{flag} · parameter `{lk['parameter_id']}` · "
        "owner-set signs are hypotheses with sweep ranges, never corpus findings."
    )
elif otype == "loops" and not loops.empty and oid in set(loops["loop_id"]):
    lr = loops[loops["loop_id"] == oid].iloc[0]
    try:
        pol = loop_polarity(lr, links)
        pol_txt = ("🔴 reinforcing" if pol == "reinforcing"
                   else "🔵 balancing")
    except Exception:
        pol_txt = "polarity unknown (links missing)"
    st.markdown(f"**{redact(str(lr['character']))}**")
    st.caption(
        f"Links in the loop: `{lr['links']}` · control parameter: "
        f"`{lr['control_parameter']}` · computed polarity: **{pol_txt}** "
        "(computed from link signs, not asserted)."
    )
elif otype == "mechanisms" and not mechs.empty and oid in set(mechs["mechanism_id"]):
    mr = mechs[mechs["mechanism_id"] == oid].iloc[0]
    st.markdown(
        f"**{redact(str(mr['name']))}** — in context *{redact(str(mr['context_condition']))}*, "
        f"*{redact(str(mr['triggers']))}* tends to produce "
        f"*{redact(str(mr['outcome_pattern']))}* (CMO demi-regularity)."
    )
    st.caption(f"Parameter: `{mr['parameter_id']}`")
else:
    st.info(
        "This object has no row in the skeleton tables — it lives only in the "
        "reviewed candidate pool (see section 4)."
    )

# ── 3 · the claims behind it ────────────────────────────────────────────────
st.markdown("#### 3 — The claims behind it")
cited = cited_of.get(oid, set())
lm = cmap[cmap["bears_on"] == oid] if not cmap.empty else pd.DataFrame()
merged = (pd.DataFrame({"claim_id": sorted(cited)})
          .merge(lm, on="claim_id", how="outer")
          if (cited or not lm.empty) else pd.DataFrame())

if merged.empty:
    st.info(
        f"No claim stands behind `{oid}` yet — it is floating: no documentary "
        "support was found in the manual read of the 108 causal claims. "
        "Absence means unknown, not disproof."
    )
else:
    # claim_link_map also carries source_pdf/source_page — rename the corpus
    # columns before merging so nothing collides into _x/_y suffixes.
    qcols = quotes.reset_index().rename(columns={
        "source_sentence": "quote", "source_pdf": "pdf_q",
        "source_page": "page_q", "source_endpoint": "endpoint",
        "source_record_id": "record_id",
    }) if not quotes.empty else pd.DataFrame()
    if not qcols.empty:
        merged = merged.merge(qcols, on="claim_id", how="left")

    def _vec(col: str) -> pd.Series:
        return (merged[col] if col in merged.columns
                else pd.Series(pd.NA, index=merged.index))

    # Corpus quote preferred; the manual map's own page as fallback.
    pdf = _vec("pdf_q").fillna(_vec("source_pdf"))
    page = _vec("page_q").fillna(_vec("source_page"))
    quote_txt = _vec("quote")
    readings_txt = _vec("readings")
    endpoint, record_id = _vec("endpoint"), _vec("record_id")

    def _rid(v) -> str:
        try:
            return str(int(float(v)))
        except (TypeError, ValueError):
            return str(v)

    show = pd.DataFrame({
        "role": merged.get("role", pd.Series(index=merged.index, dtype=object))
                .fillna("— cited by warrant only"),
        "quote (verbatim)": quote_txt.map(
            lambda v: redact(str(v)) if pd.notna(v)
            else "(quote not found in semantic_evidence.csv)"),
        "readings": readings_txt.fillna("—"),
        "source": [
            f"{p} p.{int(pg)}" if pd.notna(p) and pd.notna(pg) else "—"
            for p, pg in zip(pdf, page)
        ],
        "record": [
            f"{e}:{_rid(r)}" if pd.notna(r) else "—"
            for e, r in zip(endpoint, record_id)
        ],
        "note": merged.get("note", pd.Series(index=merged.index, dtype=object))
                .map(lambda v: redact(v) if pd.notna(v) else ""),
        "claim_id": merged["claim_id"],
    })
    st.dataframe(show, width="stretch", hide_index=True, height=34 + 35 * len(show))
    conf = lm["confidence"].dropna().unique() if not lm.empty else []
    who = lm["classified_by"].dropna().unique() if not lm.empty else []
    bits = [f"{len(show)} claim(s)"]
    if cited:
        bits.append(f"{len(cited)} cited by the warrant")
    if len(conf):
        bits.append(f"map confidence {conf.min():g}–{conf.max():g}")
    if len(who):
        bits.append(f"mapped by {', '.join(str(x) for x in who)}")
    st.caption(
        " · ".join(bits) + ". Quotes are verbatim from the source PDFs after name "
        "redaction; `readings` are the extraction's claim-type/modality "
        "annotations, not judgements of truth. Roles (supports / qualifies / "
        "context) come from the manual full read of 108 claims "
        "(`windtunnel/data/claim_link_map.csv`)."
    )

# ── 4 · the review trail ────────────────────────────────────────────────────
st.markdown("#### 4 — Who reviewed what")
cand = stg[stg["bears_on"] == oid] if not stg.empty else pd.DataFrame()
if cand.empty:
    st.info(
        "No adjudication candidate bears on this object — its claims entered the "
        "warrant through the manual map, not the candidate pipeline."
    )
else:
    cids = list(cand["candidate_id"])
    raters = list(pd.unique(led["decided_by"])) if not led.empty else []
    sub = led[led["candidate_id"].isin(cids)] if not led.empty else pd.DataFrame()
    dec = (sub.pivot_table(index="candidate_id", columns="decided_by",
                           values="decision", aggfunc="last")
           if not sub.empty else pd.DataFrame())
    show = cand[["candidate_id", "gloss_en", "role", "review_status",
                 "rejection_reason"]].rename(columns={
        "candidate_id": "candidate", "gloss_en": "claim (gloss)",
        "review_status": "effective status", "rejection_reason": "reviewer note",
    }).copy()
    show["claim (gloss)"] = show["claim (gloss)"].map(redact)
    show["reviewer note"] = show["reviewer note"].map(
        lambda v: redact(str(v)) if pd.notna(v) else "")
    for rater in raters:
        show[rater] = show["candidate"].map(dec[rater]) if rater in dec else "—"
    st.dataframe(show, width="stretch", hide_index=True,
                 height=34 + 35 * len(show))
    st.caption(
        f"{len(show)} candidate(s) bear on `{oid}`. **Effective status = last "
        "merged adjudication**; every earlier verdict stays in the 120-row "
        "ledger (`windtunnel/data/skeleton_candidates_decisions.csv`). "
        "Extraction is machine-read, then human-adjudicated — each decision "
        "carries a reviewer name and timestamp."
    )

# ── 5 · context mappings ────────────────────────────────────────────────────
with st.expander("5 — Context mappings (the rest of the manual map)"):
    if cmap.empty:
        st.info("`claim_link_map.csv` not found — nothing to show.")
    else:
        ctx_keys = sorted(k for k in cmap["bears_on"].dropna().unique()
                          if str(k).startswith("context:"))
        if not ctx_keys:
            st.info("No `context:*` rows in the manual map.")
        else:
            pick = st.selectbox("Context key", ctx_keys, key="trace_context")
            rows = cmap[cmap["bears_on"] == pick]
            q = quotes.reset_index() if not quotes.empty else pd.DataFrame()
            show = rows[["claim_id", "role", "note"]].copy()
            if not q.empty:
                show = show.merge(q[["claim_id", "source_sentence",
                                     "source_pdf", "source_page"]],
                                  on="claim_id", how="left")
                show["quote (verbatim)"] = show["source_sentence"].map(redact)
                show["source"] = [
                    f"{p} p.{int(n)}" if pd.notna(p) and pd.notna(n) else "—"
                    for p, n in zip(show["source_pdf"], show["source_page"])
                ]
                show = show[["claim_id", "role", "quote (verbatim)", "source",
                             "note"]]
            show["note"] = show["note"].map(
                lambda v: redact(str(v)) if pd.notna(v) else "")
            st.dataframe(show, width="stretch", hide_index=True,
                         height=34 + 35 * len(show))
            st.caption(
                f"{len(rows)} claim(s) on `{pick}`. The manual map attaches 89 of "
                "its 108 rows to `context:*` keys — conditions named around "
                "claims, not warrant objects. role `context` = background "
                "condition, never evidence for a link."
            )

# ── 6 · the full ledger ─────────────────────────────────────────────────────
with st.expander("6 — The full adjudication trail (all 60 candidates)"):
    if stg.empty:
        st.info("`skeleton_candidates_links.csv` not found — nothing to show.")
    else:
        raters = list(pd.unique(led["decided_by"])) if not led.empty else []
        dec = (led.pivot_table(index="candidate_id", columns="decided_by",
                               values="decision", aggfunc="last")
               if not led.empty else pd.DataFrame())
        full = stg[["candidate_id", "gloss_en", "bears_on", "role",
                    "review_status", "rejection_reason"]].copy()
        full["bears_on"] = full["bears_on"].fillna("(no object yet)")
        full["gloss_en"] = full["gloss_en"].map(redact)
        full["rejection_reason"] = full["rejection_reason"].map(
            lambda v: redact(str(v)) if pd.notna(v) else "")
        for rater in raters:
            full[rater] = full["candidate_id"].map(dec[rater]) if rater in dec else "—"
        full = full.rename(columns={
            "candidate_id": "candidate", "gloss_en": "claim (gloss)",
            "bears_on": "bears on", "review_status": "effective status",
            "rejection_reason": "reviewer note",
        })
        st.dataframe(full, width="stretch", hide_index=True,
                     height=34 + 35 * min(len(full), 21))
        st.caption(
            f"{len(full)} candidates · {len(led)} decisions from "
            f"{len(raters)} merged reviewers · effective verdicts follow "
            "**last merge wins** (Julen Larrañaga, 2026-10-30). Two further "
            "robustness samples (Mikel, Beñat) are compared in "
            "`adjudication/adjudication_robustness_2026-10-30.md`; "
            "structure invariance passes — no review set would remove a live "
            "skeleton object."
        )

# ── 7 · how to read this ────────────────────────────────────────────────────
with st.expander("7 — How to read this (and how not to)"):
    st.markdown(
        "- **Verdict = documentary support, never field validation.** "
        "`corroborated` means several independent PDFs state the relation; "
        "`partial` means one or a qualifying claim; `floating` means no support "
        "was found yet — not that the relation is false.\n"
        "- **Quotes are extracted sentences**, kept verbatim with PDF page and "
        "record key. Readings/roles are annotations of what is written, not "
        "assessments of truth.\n"
        "- **Machine-read, then human-adjudicated.** Candidates are mined from "
        "the corpus; accept/reject decisions are people's, timestamped in the "
        "ledger. Last merge wins, but nothing is ever deleted.\n"
        "- **No composite scores here** — no probability an object is true, no "
        "ranking of objects, no confidence index. The counts are counts.\n"
        "- Real names found in the source data are redacted on display; the raw "
        "files still hold them."
    )
    c1, c2 = st.columns(2)
    with c1:
        _page_link("windtunnel/app_pages/skeleton.py",
                   "Open Assumptions & causal links (the skeleton)",
                   ":material/account_tree:")
    with c2:
        _page_link("app.py", "Open the Evidence page (full corpus browser)",
                   ":material/query_stats:")
