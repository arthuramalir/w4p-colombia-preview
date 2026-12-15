r"""Work4Progress Colombia — evidence & opinion-dynamics dashboard.

One place for the whole pipeline: 2,004 verified claims, the semantic space,
the issue-coupling matrix K / C(alpha), provenance back to the API records,
and the model assumptions.

Run:
    & ".\.venv\Scripts\python.exe" -m streamlit run streamlit_app.py   (full platform;
    standalone: -m streamlit run app.py)

Every claim on screen traces to (endpoint, record_id, attachment_id, pdf, page).
Nothing here is generated — all figures are computed from files on disk.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from file_fingerprint import fingerprint

# When hosted by the combined platform entry (streamlit_app.py), page config is
# set once in the entry; setting it again here would error. Standalone still works.
if not os.environ.get("ALC_COMBINED"):
    st.set_page_config(
        page_title="W4P Colombia — Evidence & Opinion Dynamics",
        page_icon="🇨🇴",
        layout="wide",
    )

ROOT = Path(__file__).resolve().parent
ANALYSIS = ROOT / "analysis"
EMBED = ANALYSIS / "embeddings"
VIEWS = EMBED / "views"
COUPLING = EMBED / "coupling"
PDF_TEXT = ROOT / "pdf_text"

# Real names found in raw/perceptions.json. Never render them.
# Loaded from a gitignored file (redact_names.json) so the names never
# appear in source control. Fallback: empty dict (no redaction) on a fresh
# clone without the config file.
def _load_redact() -> dict:
    cfg = ROOT / "redact_names.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}

REDACT = _load_redact()


# ─────────────────────────────────────────────────────────────────────────────
# helpers
# ─────────────────────────────────────────────────────────────────────────────
def redact(text) -> str:
    """Replace known PII. Applied to every string rendered from perceptions."""
    if not isinstance(text, str):
        return text
    for bad, good in REDACT.items():
        text = re.sub(re.escape(bad), good, text, flags=re.IGNORECASE)
        text = re.sub(re.escape(bad.title()), good, text)
    return text


def strip_html(text: str) -> str:
    """perceptions.json fields arrive as <p>…</p> HTML."""
    if not isinstance(text, str):
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_text(s: str) -> str:
    """Diacritic-folded lowercase, for locating a sentence inside a PDF page."""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).lower()


def safe_silhouette(X, labels) -> float | None:
    """Silhouette, or None if the filtered subset can't support it."""
    from sklearn.metrics import silhouette_score

    if len(X) < 3:
        return None
    counts = pd.Series(labels).value_counts()
    # a singleton cluster contributes no silhouette; needs >= 2 clusters present
    if (counts >= 2).sum() < 2:
        return None
    keep = pd.Series(labels).isin(counts[counts >= 2].index).values
    if keep.sum() < 3:
        return None
    try:
        return float(silhouette_score(X[keep], np.asarray(labels)[keep], metric="cosine"))
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# data loading (cached)
# ─────────────────────────────────────────────────────────────────────────────
# Every file load_everything reads, in order. Their content fingerprints form
# the cache key (see file_fingerprint.py): rebuilding any of them — a merge,
# a retrain, a new raw dump — invalidates the entry on the next rerun instead
# of serving stale figures until the Streamlit process restarts.
LOAD_FILES = [
    ANALYSIS / "semantic_evidence.csv",
    EMBED / "claims_index.csv",
    VIEWS / "community_assignments.csv",
    EMBED / "embeddings_local.npy",
    VIEWS / "_umap2d.npy",
    COUPLING / "K_record.csv",
    COUPLING / "K_pdf.csv",
    COUPLING / "coupling_meta.json",
    ANALYSIS / "pdf_quantities.csv",
    ANALYSIS / "text_extracted_quantities.csv",
    ANALYSIS / "pdf_record_links.csv",
    ANALYSIS / "pdf_page_manifest.csv",
    ANALYSIS / "hypergraph_nodes.csv",
    ANALYSIS / "hypergraph_incidence.csv",
    ANALYSIS / "hypergraph_summary.csv",
    ANALYSIS / "ecosystem_hypergraph_projection_nodes.csv",
    ANALYSIS / "ecosystem_hypergraph_projection_edges.csv",
    ANALYSIS / "zone_activity_summary.csv",
    ROOT / "raw" / "perceptions.json",
]


@st.cache_data(show_spinner=False)
def _load_everything_cached(*fps: str):
    se = pd.read_csv(ANALYSIS / "semantic_evidence.csv")
    ci = pd.read_csv(EMBED / "claims_index.csv")
    comm = pd.read_csv(VIEWS / "community_assignments.csv")

    # claims_index rows are positionally aligned with the embedding + UMAP rows.
    # Verified: comm.claim_id == ci.claim_id elementwise.
    emb = np.load(EMBED / "embeddings_local.npy")
    umap2 = np.load(VIEWS / "_umap2d.npy")
    assert len(ci) == len(emb) == len(umap2) == len(comm), "index/embedding misalignment"

    ci = ci.copy()
    ci["x"], ci["y"] = umap2[:, 0], umap2[:, 1]
    ci["community"] = comm["community"].values

    # provenance links (4,008 rows) get issue/zone/community for filtering
    links = se.merge(
        ci[["claim_id", "issue", "zone", "community"]], on="claim_id",
        how="left", validate="m:1",
    )
    links["zone"] = links["zone"].fillna("(unresolved)")

    K_rec = pd.read_csv(COUPLING / "K_record.csv", index_col=0)
    K_pdf = pd.read_csv(COUPLING / "K_pdf.csv", index_col=0)
    meta = json.loads((COUPLING / "coupling_meta.json").read_text(encoding="utf-8"))

    quant = pd.read_csv(ANALYSIS / "pdf_quantities.csv")
    tquant = pd.read_csv(ANALYSIS / "text_extracted_quantities.csv")
    plinks = pd.read_csv(ANALYSIS / "pdf_record_links.csv")
    pman = pd.read_csv(ANALYSIS / "pdf_page_manifest.csv")
    hnodes = pd.read_csv(ANALYSIS / "hypergraph_nodes.csv")
    hinc = pd.read_csv(ANALYSIS / "hypergraph_incidence.csv")
    hsum = pd.read_csv(ANALYSIS / "hypergraph_summary.csv")
    pnodes = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_projection_nodes.csv")
    pedges = pd.read_csv(ANALYSIS / "ecosystem_hypergraph_projection_edges.csv")
    zsum = pd.read_csv(ANALYSIS / "zone_activity_summary.csv")

    perc = json.loads((ROOT / "raw" / "perceptions.json").read_text(encoding="utf-8"))["data"]

    return dict(
        ci=ci, emb=emb, links=links, K_rec=K_rec, K_pdf=K_pdf, meta=meta,
        quant=quant, tquant=tquant, plinks=plinks, pman=pman,
        hnodes=hnodes, hinc=hinc, hsum=hsum,
        pnodes=pnodes, pedges=pedges, zsum=zsum, perc=perc,
    )


def load_everything():
    """Public loader: cache key = content fingerprints of every input file."""
    return _load_everything_cached(*[fingerprint(p) for p in LOAD_FILES])


D = load_everything()
ci, emb, links = D["ci"], D["emb"], D["links"]
K_REC, K_PDF, META = D["K_rec"], D["K_pdf"], D["meta"]
ISSUES = list(META["issues_in_order"])


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR — global filters, applied to every section below
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## Filters")
    st.caption(
        f"**{len(ci):,} verified claims** across "
        f"{ci.source_pdf.nunique()} PDFs · {links.source_record_id.nunique()} API records. "
        f"Filters apply to every section."
    )

    _zone_all = sorted(ci.zone.dropna().unique()) + ["(unresolved)"]
    _ep_all = sorted(links.source_endpoint.unique())
    _ct_all = sorted(ci.claim_type.unique())
    _mod_all = sorted(ci.modality.unique())
    _pol_all = sorted(ci.polarity.unique())
    _comm_all = sorted(ci.community.unique())
    _iss_all = ISSUES + ["unmapped"]

    f_issue = st.multiselect("Issue (14-value vocab)", _iss_all, default=_iss_all, key="f_issue")
    f_ct = st.multiselect("Claim type", _ct_all, default=_ct_all, key="f_ct")
    f_mod = st.multiselect("Modality", _mod_all, default=_mod_all, key="f_mod")
    f_pol = st.multiselect("Polarity", _pol_all, default=_pol_all, key="f_pol")
    f_zone = st.multiselect("Zone", _zone_all, default=_zone_all, key="f_zone")
    f_ep = st.multiselect("Source endpoint", _ep_all, default=_ep_all, key="f_ep")
    f_comm = st.multiselect("Louvain community", _comm_all, default=_comm_all, key="f_comm")

    st.divider()
    st.markdown("**Text search**")
    f_q = st.text_input("Spanish quote or English gloss", "", key="f_q")
    f_num = st.radio("Numbers", ["All claims", "Only with a number"],
                     horizontal=True, index=0, key="f_num")

    if st.button("Reset all filters", width="stretch"):
        # st.rerun() alone does NOT reset widget state -- the widgets keep their
        # values in session_state. Clear the keys explicitly, then rerun.
        for _k in ("f_issue", "f_ct", "f_mod", "f_pol", "f_zone",
                   "f_ep", "f_comm", "f_q", "f_num"):
            st.session_state.pop(_k, None)
        st.rerun()


def base_mask(df: pd.DataFrame) -> pd.Series:
    m = (
        df["issue"].isin(f_issue)
        & df["claim_type"].isin(f_ct)
        & df["modality"].isin(f_mod)
        & df["polarity"].isin(f_pol)
        & df["community"].isin(f_comm)
    )
    if "zone" in df.columns:
        m &= df["zone"].fillna("(unresolved)").isin(f_zone)
    if f_num == "Only with a number":
        # claims_index has no has_number column -- it carries `value` instead.
        # The provenance links carry has_number directly.
        if "has_number" in df.columns:
            m &= df["has_number"].fillna(False).astype(bool)
        else:
            m &= df["value"].notna()
    if f_q.strip():
        q = norm_text(f_q.strip())
        hay = (df["source_sentence"].fillna("") + " " + df["gloss_en"].fillna("")).map(norm_text)
        m &= hay.str.contains(q, regex=False)
    return m


# Endpoint lives on the provenance link, not the claim itself. Filter the links
# first and derive the surviving claims from them -- filtering ci directly would
# leave the endpoint multiselect doing nothing.
l_sel = links[base_mask(links) & links["source_endpoint"].isin(f_ep)].copy()
c_sel = ci[base_mask(ci) & ci["claim_id"].isin(set(l_sel["claim_id"]))].copy()

# positional alignment: c_sel preserves ci's index order, so emb rows selected
# by the same predicate line up element-for-element with c_sel.
X_sel = emb[ci.index[ci["claim_id"].isin(set(c_sel["claim_id"]))].tolist()]

st.sidebar.divider()
st.sidebar.markdown(
    f"**Selection**\n\n"
    f"- {len(c_sel):,} / {len(ci):,} claims\n"
    f"- {len(l_sel):,} / {len(links):,} provenance links\n"
    f"- {c_sel.source_pdf.nunique() if len(c_sel) else 0} PDFs"
)


# ─────────────────────────────────────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────────────────────────────────────
st.title("Work4Progress Colombia — Evidence & Opinion Dynamics")
st.caption(
    "Every claim is machine-extracted from a source PDF and 100% verbatim-verified against it. "
    "Model assumptions and citations: `MODEL_ASSUMPTIONS.md`. "
    "Semantic-space findings: `analysis/embeddings/views/RESULTS.md`."
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Claims (filtered)", f"{len(c_sel):,}", f"of {len(ci):,}")
k2.metric("Provenance links", f"{len(l_sel):,}", f"of {len(links):,}")
k3.metric("Source PDFs", f"{c_sel.source_pdf.nunique():,}")
k4.metric("API records", f"{l_sel.source_record_id.nunique():,}")
k5.metric("Issues present", f"{c_sel[c_sel.issue != 'unmapped'].issue.nunique():,}",
          f"of 14 · plus {c_sel.issue.eq('unmapped').sum():,} unmapped")
k6.metric("Communities", f"{c_sel.community.nunique():,}", "of 13")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 1. CORPUS COMPOSITION
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("1 · Corpus composition")
st.caption("What the 2,004 verified claims say, by coding dimension. "
           "`issue` is derived from free-text `themes` — see the caveat in section 4.")

# ? boxes — what each coding dimension means, in one line each.
q1, q2, q3 = st.columns(3)
with q1.popover("Issue ?"):
    st.markdown(
        "One of the **14 programmatic topics** of the program: gobernanza, turismo, "
        "comercialización, formación, empleo, agro, ambiente, financiación, género, "
        "infraestructura, juventud, territorio, etnicidad, salud.\n\n"
        "Assigned from free-text `themes` by a fixed mapping — a *label kept for "
        "legibility*, not a cluster the data found (silhouette 0.014, A-03). Claims "
        "that match no topic fall to `unmapped` (section 4).")
with q2.popover("Claim type ?"):
    st.markdown(
        "What kind of statement the claim is — "
        "`proposed_action` (a suggestion to do something), `capacity` (what an actor "
        "can do), `constraint` (a barrier), `need` (something wanted), "
        "`expected_outcome` (anticipated effect), `measured_outcome` (numbers on "
        "record), `reported_outcome` (qualitative report), `causal_claim` "
        "(“X drives Y”).")
with q3.popover("Modality ?"):
    st.markdown(
        "How the statement relates to reality — "
        "`actual` (describes what is), `hypothetical` (what could be), "
        "`conditional` (if–then), `negated` (rules something out), "
        "`neutral` (no stance).")

ca, cb, cc = st.columns(3)
with ca:
    d = c_sel["issue"].value_counts().reset_index()
    d.columns = ["issue", "n"]
    st.plotly_chart(
        px.bar(d, x="n", y="issue", orientation="h", title="Issue",
               color="n", color_continuous_scale="Blues", template="plotly_white")
        .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"},
                       coloraxis_showscale=False, height=380),
        width="stretch")
with cb:
    d = c_sel["claim_type"].value_counts().reset_index()
    d.columns = ["claim_type", "n"]
    st.plotly_chart(
        px.bar(d, x="n", y="claim_type", orientation="h", title="Claim type",
               color="n", color_continuous_scale="Teal", template="plotly_white")
        .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"},
                       coloraxis_showscale=False, height=380),
        width="stretch")
with cc:
    d = c_sel["modality"].value_counts().reset_index()
    d.columns = ["modality", "n"]
    st.plotly_chart(
        px.bar(d, x="n", y="modality", orientation="h", title="Modality",
               color="n", color_continuous_scale="Purples", template="plotly_white")
        .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"},
                       coloraxis_showscale=False, height=380),
        width="stretch")

ca, cb, cc = st.columns(3)
with ca:
    d = c_sel["zone"].fillna("(unresolved)").value_counts().reset_index()
    d.columns = ["zone", "n"]
    st.plotly_chart(
        px.bar(d, x="zone", y="n", title="Zone", color="n",
               color_continuous_scale="Oranges", template="plotly_white")
        .update_layout(showlegend=False, coloraxis_showscale=False, height=320),
        width="stretch")
with cb:
    d = l_sel["source_endpoint"].value_counts().reset_index()
    d.columns = ["endpoint", "n"]
    st.plotly_chart(
        px.bar(d, x="n", y="endpoint", orientation="h", title="Source endpoint (provenance links)",
               color="n", color_continuous_scale="Greens", template="plotly_white")
        .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"},
                       coloraxis_showscale=False, height=320),
        width="stretch")
with cc:
    d = c_sel["polarity"].value_counts().reset_index()
    d.columns = ["polarity", "n"]
    st.plotly_chart(
        px.bar(d, x="polarity", y="n", title="Polarity", color="n",
               color_continuous_scale="RdYlGn", template="plotly_white")
        .update_layout(showlegend=False, coloraxis_showscale=False, height=320),
        width="stretch")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 2. SEMANTIC SPACE
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("2 · Semantic space")
st.caption(
    "2,004 claims embedded with local MiniLM-L12-v2 (384-d, L2-normalised), projected with "
    "UMAP(cosine). Hover for the Spanish source sentence and its English gloss."
)

colour_by = st.radio(
    "Colour by", ["issue", "community", "claim_type", "modality", "zone"],
    horizontal=True, index=0,
)
show_unmapped = st.checkbox("Include `unmapped` issue", value=False)

d = c_sel.copy()
if colour_by == "issue" and not show_unmapped:
    d = d[d["issue"] != "unmapped"]
d["zone_f"] = d["zone"].fillna("(unresolved)")

if len(d):
    d["hover"] = (
        "<b>" + d["issue"] + "</b> · " + d["claim_type"] + " · " + d["modality"]
        + "<br><i>" + d["gloss_en"].str.slice(0, 130) + "</i>"
        + "<br><br>" + d["source_sentence"].str.slice(0, 200)
        + "<br><small>" + d["source_pdf"].str.slice(0, 60) + " · p." + d["source_page"].astype(str)
        + " · " + d["source_endpoint"] + " #" + d["source_record_id"].astype(str) + "</small>"
    )
    fig = px.scatter(
        d, x="x", y="y", color=colour_by, hover_data={"hover": True, "x": False, "y": False},
        template="plotly_white", height=620,
    )
    fig.update_traces(marker=dict(size=4, opacity=0.75), hoverlabel=dict(bgcolor="white"))
    fig.update_layout(
        legend_title_text=colour_by,
        xaxis=dict(showgrid=False, showticklabels=False, title=""),
        yaxis=dict(showgrid=False, showticklabels=False, title=""),
    )
    st.plotly_chart(fig, width="stretch")
else:
    st.info("No claims match the current filters.")

st.download_button(
    "Download filtered claims (CSV, with provenance)",
    d.drop(columns=["hover", "zone_f"], errors="ignore").to_csv(index=False).encode("utf-8-sig"),
    file_name="filtered_claims.csv", mime="text/csv",
)
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 3. CLAIMS EXPLORER + SOURCE CONTEXT
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("3 · Claims explorer")
st.caption("Spanish source sentence, English gloss, and the exact PDF page it came from. "
           "Expand a row to read the page context.")

if len(d):
    page = st.number_input(
        "Rows per page", 5, 200, 25,
        help="Raise this to scan faster; the source-context reader below reads real PDF text.",
    )
    view = d.sort_values(["issue", "source_pdf", "source_page"])
    st.dataframe(
        view[["claim_id", "issue", "claim_type", "modality", "polarity",
              "source_sentence", "gloss_en", "source_pdf", "source_page",
              "source_endpoint", "source_record_id"]].head(int(page)),
        width="stretch", height=420,
        column_config={
            "source_sentence": st.column_config.TextColumn("Spanish source", width="large"),
            "gloss_en": st.column_config.TextColumn("English gloss", width="large"),
        },
    )

    st.markdown("**Source context reader** — pulls the actual extracted page text from disk.")
    opts = view.sort_values(["source_pdf", "source_page"])
    # format_func is called once per option; build the labels in one pass so a
    # 2,000-row list doesn't turn into an O(n^2) scan on every rerun.
    _lbl = {
        cid: f"{cid} · {iss} · {glo}"
        for cid, iss, glo in zip(opts["claim_id"], opts["issue"], opts["gloss_en"].str.slice(0, 80))
    }
    pick = st.selectbox("Claim", options=opts["claim_id"].tolist(),
                        format_func=lambda cid: _lbl.get(cid, cid))
    row = opts[opts["claim_id"] == pick].iloc[0]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**Spanish (extracted):**  \n{row.source_sentence}")
    with c2:
        st.markdown(f"**English gloss:**  \n{row.gloss_en}")

    # claims_index carries issue/zone but NOT the attachment/batch/verification
    # fields -- those only exist in the provenance links. Pull the matching
    # link row (a claim can appear in several PDFs, so match on pdf+page too).
    prov = links[
        (links["claim_id"] == pick)
        & (links["source_pdf"] == row.source_pdf)
        & (links["source_page"] == row.source_page)
    ]
    pr = prov.iloc[0] if len(prov) else None
    if pr is not None:
        st.markdown(
            f"<small>Provenance — endpoint `{pr.source_endpoint}` · record "
            f"`{pr.source_record_id}` · attachment `{pr.source_attachment_id}` "
            f"(`{pr.source_attachment_field}`) · `{pr.source_pdf}` · page `{pr.source_page}` · "
            f"batch `{pr.source_batch}` · verbatim `{pr.match_kind}` · "
            f"offset `{pr.char_offset}` (reported `{pr.char_offset_reported}`) · "
            f"verified `{pr.char_offset_verified}`</small>",
            unsafe_allow_html=True,
        )
    else:
        st.warning("No provenance link found for this claim at this PDF page.")

    pfile = PDF_TEXT / Path(row.source_pdf).stem / f"page_{int(row.source_page):04d}.txt"
    if pfile.exists():
        raw = pfile.read_text(encoding="utf-8", errors="replace")
        probe = norm_text(row.source_sentence)[:55]
        hit = probe in norm_text(raw)
        with st.expander(f"Full page text — {pfile.name} ({len(raw):,} chars)", expanded=True):
            st.caption(
                "✅ sentence located in this page" if hit
                else "⚠ sentence NOT located in this page — worth a manual look"
            )
            st.text_area("page", raw, height=320, label_visibility="collapsed")
    else:
        st.warning(f"No extracted text at `{pfile}`.")
else:
    st.info("No claims match the current filters.")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 4. SEPARATION DIAGNOSTICS
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("4 · Does the taxonomy actually separate? (measured, not assumed)")
st.caption(
    "This is the honest core result: the 14-value issue vocabulary is kept for "
    "**legibility**, not because it carves the embedding space. Numbers below recompute "
    "on the current filter."
)

from sklearn.decomposition import PCA
from sklearn.metrics import normalized_mutual_info_score

if len(c_sel) >= 10:
    pca_full = PCA(n_components=10, random_state=0).fit(emb)
    var2 = float(pca_full.explained_variance_ratio_[:2].sum())

    # The documented silhouette(issue) = 0.014 is measured on the 14-value
    # vocabulary EXCLUDING the `unmapped` residual (n=1,844, cosine, 384-d).
    # Reproduce that exact basis so the live figure reconciles with
    # RESULTS.md and MODEL_ASSUMPTIONS.md when nothing is filtered.
    _mapped = c_sel["issue"].ne("unmapped").values
    sil_issue = safe_silhouette(X_sel[_mapped], c_sel.loc[_mapped, "issue"].values)
    sil_comm = safe_silhouette(X_sel, c_sel["community"].values)
    nmi = float(normalized_mutual_info_score(c_sel["issue"], c_sel["community"]))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Silhouette (issue)", "n/a" if sil_issue is None else f"{sil_issue:.3f}",
              help="Cosine silhouette on the 14-value vocabulary, `unmapped` excluded. "
                   "~0 = no separation.")
    m2.metric("Silhouette (community)", "n/a" if sil_comm is None else f"{sil_comm:.3f}",
              help="Same measure on the 13 Louvain communities.")
    m3.metric("PCA PC1+PC2", f"{var2*100:.1f}%", help="Variance captured by the first two PCs.")
    m4.metric("NMI community↔issue", f"{nmi:.3f}",
              help="Agreement between the unsupervised communities and the hand vocabulary.")
    st.caption(
        "**Full-corpus reference values** (nothing filtered): silhouette(issue) = **0.0142** "
        "· PC1+PC2 = 11.1% · NMI = 0.289. Both silhouettes are near zero — "
        "neither coding yields well-separated clusters, which is why the 14-value vocabulary "
        "is kept for *legibility* rather than because it carves the data.\n\n"
        "⚠ **One figure does not reconcile:** `RESULTS.md` and `MODEL_ASSUMPTIONS.md` record "
        "silhouette(community) = 0.067, but the same cosine measure computed here gives "
        "**0.060** (0.034 euclidean, −0.338 on the 2-d UMAP). The gap is immaterial to the "
        "conclusion but the basis differs — reconcile before quoting 0.067 in the proposal."
    )

    ct = pd.crosstab(c_sel["issue"], c_sel["community"])
    st.markdown("**Issue × community — where the two codings disagree**")
    st.plotly_chart(
        px.imshow(ct, text_auto=True, aspect="auto", color_continuous_scale="Blues",
                  template="plotly_white", height=340)
        .update_layout(xaxis_title="Louvain community", yaxis_title="issue"),
        width="stretch",
    )
else:
    st.info("Need at least 10 claims for separation diagnostics.")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 5. COUPLING MATRIX K / C(alpha)
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("5 · Issue-coupling matrix  K  and  C(α) = (1−α)I + αK")

with st.container(border=True):
    st.markdown("**In plain language — what you are looking at**")
    kp1, kp2 = st.columns(2)
    with kp1:
        st.markdown(
            "**K — who appears with whom.** A count of co-mentions: for every pair of "
            "issues, how often the two are discussed *together in the same claim or API "
            "record*. Each row is normalised to 1, so a row reads: *“when this issue "
            "comes up, which others travel with it, and how much.”*")
        st.markdown(
            "**K is not:** causation · what anyone thinks (it is the institution's own "
            "prose — A-04) · direction (A→B and B→A score identically — the artifact "
            "check on the right demonstrates it, A-05).")
    with kp2:
        st.markdown(
            "**C(α) — the blend you choose.** `(1−α)·I + α·K` interpolates between "
            "“issues move independently” (α=0) and “issues co-move as the corpus "
            "suggests” (α=1). α is **an assumption you declare, not a measurement** — "
            "the corpus cannot identify coupling (A-02), so α is swept as a parameter "
            "(A-01/A-09).")
        st.markdown(
            "The 14 issues are retained for legibility, not because the data separates "
            "them (silhouette 0.014 — A-03).")
st.caption(
    "`K` is **row-stochastic** (rows sum to 1). Assumptions A-01…A-09: "
    "`MODEL_ASSUMPTIONS.md`."
)

src = st.radio("K source", ["API records (primary)", "PDFs (sensitivity)"], horizontal=True)
Kdf = K_REC if src.startswith("API") else K_PDF
Km = Kdf.values.astype(float)

a1, a2 = st.columns([2, 1])
with a1:
    alpha = st.slider("α  (cognitive coupling)", 0.0, 1.0, 0.5, 0.01,
                      help="α=0 → identity (no cross-issue influence). α=1 → full K.")
    Cab = (1 - alpha) * np.eye(len(Km)) + alpha * Km
    st.plotly_chart(
        px.imshow(Cab, x=ISSUES, y=ISSUES, text_auto=".2f", color_continuous_scale="RdBu_r",
                  zmin=0, zmax=max(0.25, float(Cab.max())), template="plotly_white", height=520,
                  title=f"C(α={alpha:.2f})")
        .update_layout(xaxis_title="source issue q (drawn FROM)",
                       yaxis_title="target issue p (dragged)"),
        width="stretch",
    )
with a2:
    rho = float(np.abs(np.linalg.eigvals(Cab)).max())
    dev = float(np.abs(Cab.sum(axis=1) - 1.0).max())
    st.metric("ρ(C(α))", f"{rho:.6f}", help="Spectral radius. 1.0 = neutrally stable.")
    st.metric("max |rowsum − 1|", f"{dev:.2e}", help="Row-stochasticity check.")
    st.metric("min entry", f"{Cab.min():.4f}", help="No negative entries — keeps the interval property.")
    st.markdown(
        "**Why this matters**  \n"
        "ρ(C(α)) = 1.0 for the entire α ∈ [0,1] range, so the sweep **cannot destabilise** "
        "the MFJ dynamics. That is a property of row-stochasticity, not a finding."
    )
    v = META["asymmetry_provenance_test"]
    st.markdown(
        f"**⚠ Asymmetry in K is an artifact**  \n"
        f"|K−Kᵀ|/|K| looks like directionality ({META['verify_primary']['asymmetry']:.3f}), but a "
        f"log-ratio fit across all {v['pairs']} pairs has residual **{v['residual_max']:.1e}** at "
        f"rank {v['rank']}/{v['rank_max']} — fully explained by one prevalence vector "
        f"(Spearman vs claim count = {v['spearman_r_vs_counts']:.3f}). "
        f"**Do not read directional coupling out of K.**"
    )

st.markdown("**Top off-diagonal couplings** — K[p][q] = how much an opinion on q loads on p.")
Kt = Kdf.stack().reset_index()
Kt.columns = ["target_p", "source_q", "weight"]
Kt = Kt[Kt["target_p"] != Kt["source_q"]].sort_values("weight", ascending=False).head(20)
st.dataframe(Kt, width="stretch", height=380)

st.caption(
    f"Built from {META['n_claims_used']:,} claims over {META['n_api_records']} API records "
    f"and {META['n_pdfs']} PDFs. Co-occurrence unit: {META['cooccurrence_unit_primary']}. "
    f"Rule: {META['cooccurrence_rule']}. Smoothing ε = {META['smoothing_epsilon']}. "
    f"Agreement record-vs-PDF: Pearson 0.9880. `unmapped` excluded — it is a coding residual, "
    f"not an opinion dimension."
)

# ── Loops: what the coupling could set in motion ──────────────────────────────
st.markdown("#### Loops — what the coupling could set in motion")
st.caption(
    "Coupling (K) says which issues *travel together in text*. Loops say what could make "
    "them *move over time*: signed causal chains from the causal skeleton "
    "(`windtunnel/data/skeleton_*.csv`). Polarity is **computed from link signs**, never "
    "read off the loop name — the same four loops as the wind tunnel's Causal skeleton page."
)

_SK_DIR = ROOT / "windtunnel" / "data"
try:
    _lp = pd.read_csv(_SK_DIR / "skeleton_loops.csv")
    _lk = pd.read_csv(_SK_DIR / "skeleton_links.csv")
    _vr = pd.read_csv(_SK_DIR / "skeleton_variables.csv")
    _sign = {r.link_id: int(r.sign) for r in _lk.itertuples()}
    _vname = {r.variable_id: r.name for r in _vr.itertuples()}
except Exception as _err:  # failure-tolerant: a missing skeleton never kills the page
    _lp = None
    st.caption(f"Loop block unavailable — {_err}")


def _polarity_of(ids: list) -> str:
    """Product of link signs. The loop_id prefix (R/B) is never trusted."""
    s = 1
    for i in ids:
        s *= _sign.get(i, 1)
    return "reinforcing" if s >= 0 else "balancing"


def _closure_of(sub: pd.DataFrame) -> tuple:
    """Diagnose the link set itself: closed cycle, open chain, or disconnected."""
    edges = list(zip(sub["from"], sub["to"]))
    if len(edges) == 1:
        return "open", "△ **open chain** — a single link; no return edge in the skeleton"
    nodes = set(sub["from"]) | set(sub["to"])
    if all((sub["from"] == n).sum() == 1 and (sub["to"] == n).sum() == 1 for n in nodes):
        return "cycle", "✓ **closes on itself** — a true feedback loop in the current skeleton"
    used, cur = {0}, edges[0][1]
    while True:
        nxt = next((i for i, (a, _b) in enumerate(edges)
                    if i not in used and a == cur), None)
        if nxt is None:
            break
        used.add(nxt)
        cur = edges[nxt][1]
    if len(used) == len(edges):
        return "chain", "△ **open chain** — every link connects, but nothing closes the cycle"
    return "split", "✗ **does not connect** — the links share no path in the current skeleton"


def _loop_figure(sub: pd.DataFrame, colour: str) -> go.Figure:
    """Variables as nodes on a circle, links as signed directed arrows."""
    order = []
    for _, r in sub.iterrows():
        for node in (r["from"], r["to"]):
            if node not in order:
                order.append(node)
    n = len(order)
    ang = [2 * np.pi * i / n - np.pi / 2 for i in range(n)]
    pos = {v: (float(np.cos(a)), float(np.sin(a))) for v, a in zip(order, ang)}

    def _label(v: str) -> str:
        name = _vname.get(v, v)
        return (name[:26] + "…") if len(name) > 26 else name

    def _textpos(xy) -> str:
        x, y = xy
        if y > 0.5:
            return "top center"
        if y < -0.5:
            return "bottom center"
        return "middle right" if x < 0 else "middle left"

    fig = go.Figure()
    fig.add_scatter(
        x=[pos[v][0] for v in order], y=[pos[v][1] for v in order],
        mode="markers+text", text=[_label(v) for v in order],
        textposition=[_textpos(pos[v]) for v in order],
        textfont=dict(size=8, color="#3d3a2a"),
        marker=dict(size=13, color="#f4f3ed", line=dict(color="#3d3a2a", width=1.5)),
        hovertext=[_vname.get(v, v) for v in order], hoverinfo="text", showlegend=False)

    for idx, (_, r) in enumerate(sub.iterrows()):
        x0, y0 = pos[r["from"]]
        x1, y1 = pos[r["to"]]
        dx, dy = x1 - x0, y1 - y0
        length = float(np.hypot(dx, dy)) or 1.0
        ux, uy = dx / length, dy / length
        px_, py_ = -uy, ux                       # perpendicular: separates
        off = 0.14 * (1 if idx % 2 == 0 else -1)  # anti-parallel duplicates
        pad = 0.15                               # keep the tip outside the node disc
        sx, sy = x0 + ux * pad + px_ * off, y0 + uy * pad + py_ * off
        ex, ey = x1 - ux * pad + px_ * off, y1 - uy * pad + py_ * off
        fig.add_annotation(
            x=ex, y=ey, ax=sx, ay=sy, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.3, arrowwidth=1.6,
            arrowcolor=colour)
        fig.add_scatter(
            x=[(sx + ex) / 2], y=[(sy + ey) / 2], mode="text",
            text=["+" if int(r["sign"]) > 0 else "−"],
            textfont=dict(size=13, color=colour), showlegend=False, hoverinfo="skip")

    fig.update_layout(
        height=240, showlegend=False, template="plotly_white",
        margin=dict(l=6, r=6, t=6, b=6),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False,
                   range=[-1.6, 1.6]),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False,
                   range=[-1.45, 1.5]))
    return fig


if _lp is not None:
    _rows = list(_lp.itertuples())
    for _pair in range(0, len(_rows), 2):
        _cols = st.columns(2)
        for _k, _r in enumerate(_rows[_pair:_pair + 2]):
            _ids = [s.strip() for s in str(_r.links).split(",") if s.strip()]
            _sub = _lk[_lk["link_id"].isin(_ids)]
            with _cols[_k].container(border=True):
                if not len(_sub):
                    st.markdown(f"**`{_r.loop_id}`** — links not found in "
                                f"`skeleton_links.csv` ({', '.join(_ids)})")
                    continue
                _pol = _polarity_of(_ids)
                _kind, _kind_txt = _closure_of(_sub)
                _colour = "#bb5a38" if _pol == "reinforcing" else "#4a6d8c"
                st.markdown(
                    f"**`{_r.loop_id}`** · computed: **{_pol}** · "
                    f"control: `{_r.control_parameter}`")
                st.plotly_chart(_loop_figure(_sub, _colour), width="stretch",
                                key=f"loop_fig_{_r.loop_id}")
                st.markdown(_kind_txt)
                for _, _e in _sub.iterrows():
                    st.markdown(
                        f"- `{_e['link_id']}` {_vname.get(_e['from'], _e['from'])} → "
                        f"{_vname.get(_e['to'], _e['to'])} "
                        f"(**{'+' if int(_e['sign']) > 0 else '−'}**, "
                        f"{int(_e['lag_quarters'])}q lag)")
                st.caption(str(_r.character))
    st.caption(
        "**Closure check — an M1 question:** only `R1_trust_participation` closes as a "
        "true cycle in the current 5-link skeleton; `R2` and `B1` name chains whose "
        "closing edge is not in the link table, and `R3` is a single link. The diagram "
        "draws the skeleton *as it is* — at the stakeholder round, decide: add the "
        "missing links or drop the loops."
    )
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 6. PROVENANCE
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("6 · Provenance — every claim traces back to an API record")
st.caption("98/98 PDFs downloaded, 1,000 pages, 248.5 MB, 0 failures. "
           "195 PDF→record pairs. The chain is: endpoint → record_id → attachment_id → PDF → page.")

p1, p2 = st.columns(2)
with p1:
    d = D["plinks"].groupby("endpoint").agg(
        pdfs=("pdf_filename", "nunique"), records=("record_id", "nunique"),
        pages=("pdf_pages", "sum"), mb=("pdf_bytes", lambda s: s.sum() / 1e6),
    ).reset_index().sort_values("pdfs", ascending=False)
    st.dataframe(d, width="stretch", height=340,
                 column_config={"mb": st.column_config.NumberColumn("MB", format="%.1f")})
with p2:
    pm = D["pman"].groupby("pdf").agg(pages=("page", "count"), chars=("chars", "sum")).reset_index()
    st.plotly_chart(
        px.histogram(pm, x="chars", nbins=40, title="Extracted text per PDF (chars)",
                     template="plotly_white", height=340)
        .update_layout(xaxis_title="total chars", showlegend=False),
        width="stretch",
    )

with st.expander("Per-page manifest (1,000 pages)"):
    st.dataframe(D["pman"][["pdf", "page", "chars", "is_low_text", "endpoints",
                            "record_ids", "record_names"]].head(300),
                 width="stretch", height=360)
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 7. EXTRACTED QUANTITIES
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("7 · Extracted quantities")
st.caption(
    "Regex pass over the PDF text. Useful for a numeric sanity check, but weak on narrative — "
    "378 of 423 hits were bare `%` signs, which is why the LLM layer is primary."
)

q1, q2 = st.columns(2)
with q1:
    st.markdown(f"**PDF quantities** ({len(D['quant']):,} rows)")
    st.dataframe(D["quant"][["pdf", "page", "metric", "value", "source_sentence"]]
                 .head(200), width="stretch", height=400)
with q2:
    st.markdown(f"**Structured quantities** ({len(D['tquant']):,} rows)")
    st.dataframe(D["tquant"].head(100), width="stretch", height=400)
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 8. ECOSYSTEM NETWORK
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("8 · Ecosystem network")
st.caption(
    "Hypergraph over the API records, projected to a bipartite graph. "
    f"{len(D['pnodes']):,} nodes · {len(D['pedges']):,} edges."
)

nd = D["pnodes"].copy()
ed = D["pedges"].copy()
types = sorted(nd["node_type"].unique())
ntype = st.multiselect("Node type", types, default=types,
                       help="Uncheck to reduce the figure.")

keep = nd[nd["node_type"].isin(ntype)]
keep_ids = set(keep["Id"])
e_keep = ed[ed["Source"].isin(keep_ids) & ed["Target"].isin(keep_ids)]
st.caption(f"Showing {len(keep):,} nodes · {len(e_keep):,} edges after filter.")

if len(keep) and len(e_keep):
    import networkx as nx

    g = nx.Graph()
    for _, r in keep.iterrows():
        g.add_edge(r["Id"], r["Id"])  # ensure isolated nodes appear
    for _, r in e_keep.iterrows():
        g.add_edge(r["Source"], r["Target"])
    pos = nx.spring_layout(g, k=0.55, seed=42, iterations=60)

    deg = dict(g.degree())
    fig = go.Figure()
    for t in sorted(keep["node_type"].unique()):
        sub = keep[keep["node_type"] == t]
        xs = [pos[n][0] for n in sub["Id"] if n in pos]
        ys = [pos[n][1] for n in sub["Id"] if n in pos]
        sz = [4 + 2 * np.log1p(deg.get(n, 1)) for n in sub["Id"] if n in pos]
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="markers", name=t, marker=dict(size=sz),
            text=[redact(str(v))[:70] for v in sub["Label"] if v is not None],
            hovertemplate="%{text}<extra>" + t + "</extra>",
        ))
    fig.update_layout(
        template="plotly_white", height=640, legend_title_text="node type",
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(showgrid=False, showticklabels=False),
        hoverlabel=dict(bgcolor="white"),
    )
    st.plotly_chart(fig, width="stretch")
else:
    st.info("Nothing to draw for this filter.")

n1, n2, n3 = st.columns(3)
with n1:
    st.markdown("**Hypergraph by record type**")
    st.dataframe(D["hsum"].sort_values("hyperedges", ascending=False).head(25),
                 width="stretch", height=320)
with n2:
    st.markdown("**Zone activity**")
    st.dataframe(D["zsum"], width="stretch", height=320)
with n3:
    st.markdown("**Node degree / betweenness (top 20)**")
    top = D["pnodes"].sort_values("degree", ascending=False).head(20)
    st.dataframe(top[["Label", "node_type", "degree", "betweenness"]],
                 width="stretch", height=320)
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 9. PERCEPTIONS (individual voice)
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("9 · Perceptions — the individual-voice layer")
st.caption(
    f"{len(D['perc'])} person-level perception records. This is the **only** individual-voice "
    "source in the corpus, and the substrate for speaker-attributed profiles. "
    "Real names are redacted on display."
)

rows = []
for rec in D["perc"]:
    a = rec.get("attributes", {})
    rows.append({
        "id": rec.get("id"),
        "gender": a.get("gender"),
        "age": a.get("age"),
        "estado_civil": a.get("estado_civil"),
        "occupation": a.get("occupation"),
        "zone": a.get("zone") or a.get("zones"),
        "retos": redact(strip_html(a.get("retos", ""))),
        "oportunidades": redact(strip_html(a.get("oportunidades", ""))),
    })
pdf_ = pd.DataFrame(rows)

g1, g2, g3 = st.columns(3)
with g1:
    d = pdf_["gender"].value_counts().reset_index()
    d.columns = ["gender", "n"]
    st.plotly_chart(px.bar(d, x="gender", y="n", title="Gender", template="plotly_white",
                           height=280).update_layout(showlegend=False), width="stretch")
with g2:
    d = pdf_["age"].value_counts().reset_index()
    d.columns = ["age", "n"]
    st.plotly_chart(px.bar(d, x="n", y="age", orientation="h", title="Age",
                           template="plotly_white", height=280)
                    .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"}),
                    width="stretch")
with g3:
    d = pdf_["occupation"].value_counts().head(12).reset_index()
    d.columns = ["occupation", "n"]
    st.plotly_chart(px.bar(d, x="n", y="occupation", orientation="h", title="Occupation (top 12)",
                           template="plotly_white", height=280)
                    .update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"}),
                    width="stretch")

st.markdown("**Read a record**")
_plbl = {
    r.id: f"#{r.id} · {r.gender} · {r.age}" for r in pdf_.itertuples()
}
pid = st.selectbox("Perception", options=pdf_["id"].tolist(),
                   format_func=lambda i: _plbl.get(i, f"#{i}"))
r = pdf_[pdf_["id"] == pid].iloc[0]
c1, c2 = st.columns(2)
with c1:
    st.markdown(f"**Retos (challenges)**  \n{r.retos or '—'}")
with c2:
    st.markdown(f"**Oportunidades (opportunities)**  \n{r.oportunidades or '—'}")
st.caption("⚠ Two real full names exist in `raw/perceptions.json` among 63 fictitious ones. "
           "They are redacted above; the source file still holds them — see the open items in "
           "MODEL_ASSUMPTIONS.md.")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 10. HYPERGRAPH NN (test layer)
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("10 · Hypergraph neural net — exploratory layer")
st.caption(
    "Learned embeddings over the evidence hypergraph (`hypergraph_nn/`). The saved "
    "checkpoint is a legacy exploratory fit: its reported link score reused link labels "
    "during training and epoch selection, so it is not an independent test result. See "
    "`hypergraph_nn/BASELINE_AUDIT.md` for the separate five-seed benchmark. Attention "
    "weights are modelling choices, not observed relationship strength; candidates are "
    "not impact forecasts."
)

CKPT_NN = ROOT / "hypergraph_nn" / "checkpoints"


@st.cache_data(show_spinner=False)
def load_nn():
    if (CKPT_NN / "display.json").exists():
        display = json.loads((CKPT_NN / "display.json").read_text(encoding="utf8"))
        blob = display["metrics"]
        blob["node_embeddings"] = np.load(CKPT_NN / "nodes.npy", allow_pickle=False)
        blob["hedge_embeddings"] = np.empty((display["edge_count"], 0))
        best = {"config": display["config"]}
    else:
        import torch
        blob = torch.load(CKPT_NN / "embeddings.pt", map_location="cpu", weights_only=False)
        best = torch.load(CKPT_NN / "best.pt", map_location="cpu", weights_only=False)
    hist = json.loads((CKPT_NN / "training_history.json").read_text(encoding="utf-8"))
    cands = json.loads((CKPT_NN / "intervention_candidates.json").read_text(encoding="utf-8"))
    diag = json.loads((CKPT_NN / "nn_diagnostics.json").read_text(encoding="utf-8"))
    return blob, best, hist, cands, diag


@st.cache_data(show_spinner=False)
def load_shap():
    p = CKPT_NN / "shap_explanations.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


if not any((CKPT_NN / fn).exists() for fn in ("embeddings.pt", "display.json")):
    st.info(
        "No neural-net artifacts yet. From the repository root run:\n\n"
        "```powershell\n"
        '& ".venv\\Scripts\\python.exe" "data\\work4progress_colombia\\hypergraph_nn\\train.py"\n'
        '& ".venv\\Scripts\\python.exe" "data\\work4progress_colombia\\hypergraph_nn\\interventions.py"\n'
        "```"
    )
else:
    blob, best, hist, cands, diag = load_nn()
    cfg = best.get("config", {})
    Z = np.asarray(blob["node_embeddings"])

    audit_path = ROOT / "hypergraph_nn" / "baseline_audit_results.csv"
    if audit_path.exists():
        audit = pd.read_csv(audit_path)
        matched = audit[audit["negative_set"] == "same_type_degree_matched"]
        means = matched.groupby("scorer")["roc_auc"].mean()
        nn_mean = means.get("hypergraph_nn", float("nan"))
        pa_mean = means.get("preferential_attachment", float("nan"))
        nn_rows = matched[matched["scorer"] == "hypergraph_nn"]
        pa_rows = matched[matched["scorer"] == "preferential_attachment"]
        wins = int((nn_rows.sort_values("seed")["roc_auc"].to_numpy()
                    > pa_rows.sort_values("seed")["roc_auc"].to_numpy()).sum())
        st.warning(
            f"Independent audit, 5 seeds: NN mean ROC-AUC {nn_mean:.3f}; "
            f"preferential-attachment baseline {pa_mean:.3f}; NN higher in {wins}/5 seeds. "
            "The historical checkpoint score below is not an independent test result. "
            "Full split and negative-matching diagnostics: `hypergraph_nn/BASELINE_AUDIT.md`.",
            icon=":material/fact_check:",
        )
        st.caption(
            "New independent retraining runs are versioned under "
            "`hypergraph_nn/checkpoints/independent_runs/`. The candidate list and embedding "
            "plots below still come from the preserved legacy full-graph checkpoint; the "
            "independent run is not yet wired into candidate generation."
        )

    q1, q2, q3, q4, q5 = st.columns(5)
    q1.metric("Legacy checkpoint link AUC", f"{blob['test_link_auc']:.3f}",
              help="Not an independent test score: these same link labels were used in "
                   "the link loss and epoch selection. Do not quote as held-out performance.")
    q2.metric("Best epoch", str(blob["best_epoch"]))
    q3.metric("Nodes / hyperedges", f"{Z.shape[0]} / {blob['hedge_embeddings'].shape[0]}")
    q4.metric("Candidates", str(cands["n_candidates"]))
    q5.metric("Degenerate pairs dropped", str(diag["n_degenerate_dropped"]),
              help="Same-zone actor pairs with embedding cosine ≥ 0.995 — the encoder "
                   "cannot distinguish them, so they are dropped, not ranked. See ISSUES.md B1.")

    st.caption(
        f"Architecture: {cfg.get('hidden')}d × {cfg.get('layers')} layers × "
        f"{cfg.get('heads')} heads · seed {cfg.get('seed')} · "
        f"{'no-attention (role-gated mean)' if cfg.get('no_attention') else 'attention'} · "
        "CPU-only torch (ISSUES.md B14)."
    )

    nn_diag_tab, nn_cand_tab, nn_shap_tab = st.tabs(
        ["Derived diagnostics", "Intervention candidates", "Explanations (SHAP)"])

    # ---------------------------------------------------------- diagnostics
    with nn_diag_tab:
        curve = pd.DataFrame([
            {"epoch": h["epoch"],
             "link loss (train)": h["train"].get("link"),
             "link loss (val)": h["val"].get("link"),
             "total loss (train)": h["train"].get("total"),
             "total loss (val)": h["val"].get("total"),
             "val link AUC": h["val"].get("link_auc_val"),
             "isolation accuracy (val)": h["val"].get("isolation_acc_val"),
             "isolation recall (val)": h["val"].get("isolation_recall_val")}
            for h in hist
        ])
        _best = (curve.loc[curve["val link AUC"].idxmax()]
                 if curve["val link AUC"].notna().any() else None)
        _line_pal = {
            "link loss (train)": "#bb5a38", "link loss (val)": "#4a6d8c",
            "total loss (train)": "#bb5a38", "total loss (val)": "#4a6d8c",
            "isolation accuracy (val)": "#bb5a38",
            "isolation recall (val)": "#4a6d8c",
        }

        c1, c2 = st.columns(2)
        with c1:
            _m = curve.melt(id_vars="epoch",
                            value_vars=["link loss (train)", "link loss (val)"],
                            var_name="series", value_name="loss")
            st.plotly_chart(
                px.line(_m, x="epoch", y="loss", color="series",
                        color_discrete_map=_line_pal, template="plotly_white",
                        height=280, title="Link-prediction loss — train vs held-out")
                .update_layout(legend_title_text="", xaxis_title="epoch",
                               yaxis_title="loss"),
                width="stretch")
        with c2:
            _auc = (
                px.line(curve, x="epoch", y="val link AUC", template="plotly_white",
                        height=280, title="Legacy link AUC on supervised target set — per epoch")
                .add_hline(y=0.5, line_dash="dot", annotation_text="0.5 reference")
            )
            if _best is not None:
                _auc = _auc.add_vline(
                    x=int(_best["epoch"]), line_dash="dot", line_color="#bb5a38",
                    annotation_text=(f"best: epoch {int(_best['epoch'])} · "
                                     f"{_best['val link AUC']:.3f}"),
                    annotation_font_color="#bb5a38")
            st.plotly_chart(_auc.update_layout(showlegend=False, xaxis_title="epoch"),
                            width="stretch")
        c3, c4 = st.columns(2)
        with c3:
            _m = curve.melt(id_vars="epoch",
                            value_vars=["total loss (train)", "total loss (val)"],
                            var_name="series", value_name="loss")
            st.plotly_chart(
                px.line(_m, x="epoch", y="loss", color="series",
                        color_discrete_map=_line_pal, template="plotly_white",
                        height=280, title="Total training objective — train vs held-out")
                .update_layout(legend_title_text="", xaxis_title="epoch",
                               yaxis_title="loss"),
                width="stretch")
        with c4:
            _m = curve.melt(id_vars="epoch",
                            value_vars=["isolation accuracy (val)",
                                        "isolation recall (val)"],
                            var_name="series", value_name="score")
            st.plotly_chart(
                px.line(_m, x="epoch", y="score", color="series",
                        color_discrete_map=_line_pal, template="plotly_white",
                        height=280, title="Isolated-actor detection — held-out")
                .update_layout(legend_title_text="", xaxis_title="epoch",
                               yaxis_title="score", yaxis_range=[-0.02, 1.05]),
                width="stretch")
        st.caption(
            f"{len(curve)} epochs · single seed"
            + (f" · **best legacy AUC {_best['val link AUC']:.3f} at epoch "
               f"{int(_best['epoch'])}**" if _best is not None else "")
            + ". The legacy fit used these link labels in its training loss and epoch "
              "selection, so this curve is not independent validation. See the separate "
              "five-seed baseline audit above."
        )

        st.markdown("**Learned node embeddings** (PCA for display; the deliverable is the full space)")
        hn = D["hnodes"].copy()
        hn["idx"] = hn["node_id"].map(blob["node_to_idx"])
        hn = hn.dropna(subset=["idx"]).copy()
        hn["idx"] = hn["idx"].astype(int)
        deg_map = D["hinc"].groupby("node_id").size()
        hn["degree"] = hn["node_id"].map(deg_map).fillna(0).astype(int)
        hn["size"] = 3 + 2 * np.log1p(hn["degree"])
        xy = PCA(n_components=2, random_state=0).fit_transform(Z)
        hn["p1"] = xy[hn["idx"].values, 0]
        hn["p2"] = xy[hn["idx"].values, 1]
        hn["label_r"] = [redact(str(v))[:60] for v in hn["label"]]

        _nt_all = sorted(hn["node_type"].unique())
        _nt_sel = st.multiselect("Node type", _nt_all, default=_nt_all, key="nn_nt")
        hn_s = hn[hn["node_type"].isin(_nt_sel)]
        if len(hn_s):
            st.plotly_chart(
                px.scatter(hn_s, x="p1", y="p2", color="node_type", size="size",
                           hover_data={"label_r": True, "degree": True, "idx": False,
                                       "p1": False, "p2": False, "size": False},
                           template="plotly_white", height=560)
                .update_layout(xaxis=dict(showgrid=False, showticklabels=False),
                               yaxis=dict(showgrid=False, showticklabels=False),
                               legend_title_text="node type",
                               hoverlabel=dict(bgcolor="white")),
                width="stretch")

        d1, d2 = st.columns(2)
        with d1:
            st.markdown("**Coordination concentration by zone** (Herfindahl over "
                        "responsible/leader roles)")
            st.dataframe(pd.DataFrame(diag["coordination_concentration"]),
                         width="stretch", height=200)
            st.markdown("**Actors with degree ≤ 2**")
            st.dataframe(pd.DataFrame(diag["isolated_actors"]), width="stretch", height=240)
        with d2:
            st.markdown("**Zones missing a whole stage**")
            if diag["stage_gaps"]:
                st.dataframe(pd.DataFrame(diag["stage_gaps"]), width="stretch", height=200)
            else:
                st.success("No zone is missing an entire stage (≥1 hyperedge per stage "
                           "exists in each zone). Verify this isn't a documentation "
                           "artifact — ISSUES.md B6.")
            st.markdown("**Same-zone actor pairs with no shared hyperedge** (top cosine)")
            st.dataframe(pd.DataFrame(diag["missing_links"]), width="stretch", height=240)

    # ---------------------------------------------------------- candidates
    with nn_cand_tab:
        st.caption(
            "**Evidence classes** — `observed` = from the API hypergraph · "
            "`derived` = deterministic or embedding-derived · `assumed_effect` = "
            "scenario assumptions for the decision-support layer, never forecasts. "
            "Governance users review and can reject each candidate."
        )
        cand_df = pd.DataFrame(cands["candidates"])
        if len(cand_df):
            f_type = st.multiselect(
                "Intervention type", sorted(cand_df["intervention_type"].unique()),
                default=sorted(cand_df["intervention_type"].unique()), key="nn_c_type")
            f_cz = st.multiselect(
                "Target zone", sorted(cand_df["target_zone"].dropna().unique()),
                default=sorted(cand_df["target_zone"].dropna().unique()), key="nn_c_zone")
            sel = cand_df[cand_df["intervention_type"].isin(f_type)
                          & cand_df["target_zone"].isin(f_cz)]

            st.dataframe(
                sel.assign(
                    description=[redact(d) for d in sel["description"]],
                    actors=[" · ".join(redact(a) for a in aa) for aa in sel["target_actors"]],
                    risks=["; ".join(r) for r in sel["risks"]],
                )[["intervention_type", "target_zone", "actors", "confidence",
                   "priority", "description", "risks"]],
                width="stretch", height=420,
                column_config={"description": st.column_config.TextColumn(width="large")})

            st.markdown("**Candidate detail** (evidence vs assumptions)")
            for i, (_, c) in enumerate(sel.iterrows(), 1):
                with st.expander(
                        f"{i}. [{c['intervention_type']}] {redact(c['description'])[:110]}"):
                    st.markdown(
                        f"**Zone:** {c['target_zone']} · **confidence** {c['confidence']} · "
                        f"**priority** {c['priority']} · **actors** "
                        + " · ".join(redact(a) for a in c["target_actors"]))
                    e1, e2 = st.columns(2)
                    with e1:
                        st.markdown("**Observed / derived evidence**")
                        st.json(c["evidence"])
                    with e2:
                        st.markdown("**Assumed effect (scenario input)**")
                        st.json(c["assumed_effect"])
                    st.caption("Risks — " + "; ".join(c["risks"]))

            st.download_button(
                "Download candidates (JSON, with evidence classes)",
                json.dumps(cands, indent=2, ensure_ascii=False).encode("utf-8"),
                file_name="intervention_candidates.json", mime="application/json")
        else:
            st.info("No candidates in the artifact files — re-run `interventions.py`.")

    # ---------------------------------------------------------- SHAP explanations
    with nn_shap_tab:
        shp = load_shap()
        if shp is None:
            st.info(
                "No SHAP artifacts yet. From the repository root run:\n\n"
                "```powershell\n"
                '& ".venv\\Scripts\\python.exe" "data\\work4progress_colombia\\hypergraph_nn\\shap_analysis.py"\n'
                "```"
            )
        else:
            meta_s = shp["metadata"]
            st.caption(
                "**DERIVED — explains the model, never the ecosystem** (not observed "
                "relationship strength). Exact group-Shapley: all 2^k coalitions per "
                "target, no sampling, no new dependencies. “All ablated” covers the "
                "listed groups only — unablated topology can still separate nodes "
                "(all-ablated candidate cosine ≈ 0.97). "
                + meta_s["stability"]
            )

            exp = shp["candidate_explanations"]

            with st.container(border=True):
                st.markdown("**How this is not a black box**")
                st.markdown(
                    "For every candidate pair, the model's score was recomputed once per "
                    "combination of evidence groups — all 2⁶ = 64 combinations, no "
                    "sampling. **The score lost when a group is removed is that group's "
                    "vote** (φ, phi). φ > 0 pushed the pair *toward*; φ < 0 pushed "
                    "*against*. Each candidate below prints its full receipt: there is no "
                    "hidden reasoning to trust — only arithmetic you can audit.")

            _gkeys = list(exp[0]["attributions"].keys())
            _gdf = pd.DataFrame([
                {"evidence group": g,
                 "mean |φ| across candidates":
                     float(np.mean([abs(c["attributions"].get(g, 0.0)) for c in exp]))}
                for g in _gkeys
            ]).sort_values("mean |φ| across candidates", ascending=True)
            st.markdown("**Which evidence the model leans on overall** — mean |φ| over "
                        "all candidates (the model's global reliance, same groups the "
                        "per-candidate receipts use)")
            st.plotly_chart(
                px.bar(_gdf, x="mean |φ| across candidates", y="evidence group",
                       orientation="h", template="plotly_white", height=300)
                .update_layout(showlegend=False, coloraxis_showscale=False),
                width="stretch")

            csum = pd.DataFrame(shp["candidate_summary"])
            flag_txt = {
                "indistinguishable_to_model": "topology only (effect < 0.02)",
                "low_semantic_evidence_structural_pattern_only":
                    "structural pattern, low semantic evidence",
                "mixed": "mixed",
            }
            cdf = pd.DataFrame({
                "#": csum["index"],
                "type": csum["type"],
                "actors": [" · ".join(redact(str(x)) for x in r["labels"]) for r in exp],
                "cosine": csum["cosine_full"],
                "total effect": csum["total_effect"],
                "semantic share": csum["semantic_share"],
                "structural share": csum["structural_share"],
                "trust flag": csum["flag"].map(flag_txt).fillna(csum["flag"]),
            })
            counts = csum["flag"].value_counts()
            m1, m2, m3 = st.columns(3)
            m1.metric("Candidates explained", len(cdf))
            m2.metric(
                "Structural pattern only",
                int(counts.get("low_semantic_evidence_structural_pattern_only", 0)),
                help="Semantic groups contribute < 15% of total |attribution| — "
                     "the similarity is structural pattern, not semantic evidence.")
            m3.metric(
                "Topology only (effect ≈ 0)", int(counts.get("indistinguishable_to_model", 0)),
                help="Ablating every listed group barely moves the cosine — the pair's "
                     "similarity comes from incidence topology alone (ISSUES.md B1).")
            st.dataframe(cdf, width="stretch", height=300)

            st.markdown(
                "**Attribution detail** — φ per group; positive = the group's presence "
                "pushed the score up; Σφ = total effect (full − all-ablated)")
            pick = st.selectbox(
                "Candidate", list(range(len(exp))),
                format_func=lambda i: (
                    f"{i + 1}. [{exp[i]['intervention_type']}] "
                    + " · ".join(redact(str(x)) for x in exp[i]["labels"]))[:120],
                key="shap_cand")
            r = exp[pick]
            phi = r["attributions"]
            adf = pd.DataFrame({"group": list(phi), "phi": list(phi.values())})
            st.plotly_chart(
                px.bar(adf, x="phi", y="group", orientation="h", template="plotly_white",
                       height=260,
                       title=(f"cosine {r['cosine_full']} → all-ablated "
                              f"{r['cosine_all_ablated']} (total effect {r['total_effect']})"))
                .update_layout(yaxis=dict(autorange="reversed"),
                               xaxis_title="φ", yaxis_title=""),
                width="stretch")
            st.caption(
                f"Trust — semantic share {r['trust']['semantic_share']} · "
                f"structural share {r['trust']['structural_share']} · "
                f"flag `{r['trust']['flag']}`"
            )

            st.markdown(
                "**Link-score explanations** (held-out true edges vs corrupted "
                "negatives — the head with validated signal)")
            st.dataframe(
                pd.DataFrame([{
                    "edge": x["kind"],
                    "node": redact(str(x["node_label"] or x["node"])),
                    "node degree": x["node_degree"],
                    "members": x["hedge_degree"],
                    "score": x["score_full"],
                    "all ablated": x["score_all_ablated"],
                    **x["attributions"],
                } for x in shp["link_explanations"]]),
                width="stretch", height=300)

            st.markdown(
                "**Proxy-head leakage audit** (ISSUES.md B9 — not a governance result)")
            pa = shp["proxy_audit"]
            if "CONFIRMED" in pa["verdict"]:
                st.warning(pa["verdict"])
            else:
                st.success(pa["verdict"])
            share = pa["mean_attribution_share"]
            sdf = pd.DataFrame({"group": list(share), "mean |share|": list(share.values())})
            st.plotly_chart(
                px.bar(sdf, x="mean |share|", y="group", orientation="h",
                       template="plotly_white", height=240,
                       title="Mean absolute attribution share across explained nodes")
                .update_layout(yaxis=dict(autorange="reversed"),
                               xaxis_title="", yaxis_title=""),
                width="stretch")
            st.dataframe(
                pd.DataFrame([{
                    "node": redact(str(x["label"] or x["node"])),
                    "degree": x["degree"],
                    "logit": x["logit_full"],
                    **x["attributions"],
                } for x in pa["nodes"]]),
                width="stretch", height=240)

            st.download_button(
                "Download SHAP explanations (JSON, with sha256 stamps)",
                json.dumps(shp, indent=2, ensure_ascii=False).encode("utf-8"),
                file_name="shap_explanations.json", mime="application/json")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 11. FIELD INSTRUMENTS & ILLUSTRATIVE TEST-COST ASSUMPTIONS
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def load_instruments():
    """Wind-tunnel rehearsal artifacts: illustrative measurement costs + recovery results.

    Failure-tolerant by design: a missing artifact returns ok=False + reason,
    so this section says what is missing instead of crashing the page.
    """
    wt = ROOT / "windtunnel"
    fi = wt / "rehearsal" / "FIELD_INSTRUMENTS.md"
    rr = wt / "rehearsal" / "RECOVERY_RESULTS.md"
    try:
        dec = json.loads((wt / "contracts" / "example_decision_output.json")
                         .read_text(encoding="utf-8"))
        man = json.loads((wt / "rehearsal" / "out" / "manifest.json")
                         .read_text(encoding="utf-8"))
        rtext = rr.read_text(encoding="utf-8")
    except Exception as e:  # noqa: BLE001 - any read/parse failure is "missing"
        return {"ok": False, "reason": f"rehearsal artifacts unreadable: {e}"}

    # RECOVERY_RESULTS.md table: | parameter | truth | estimate | tol | **verdict** | note |
    rows, neg = [], {}
    for line in rtext.splitlines():
        s = line.strip()
        if s.startswith("|") and "---" not in s and "parameter |" not in s:
            cells = [c.strip().strip("*") for c in s.strip("|").split("|")]
            if len(cells) >= 5:
                rows.append(dict(parameter=cells[0], truth=cells[1], estimate=cells[2],
                                 tol=cells[3], verdict=cells[4],
                                 note=cells[5] if len(cells) > 5 else ""))
        elif s.startswith("- verdict:"):
            neg["verdict"] = s.split("verdict:", 1)[1].strip("* ").strip()
        elif s.startswith("- r("):
            neg.setdefault("r", []).append(s.lstrip("- "))

    voi = pd.DataFrame(dec["value_of_information"])
    voi["Illustrative cost (M COP)"] = (voi.test_cost_cop / 1e6).round(1)
    return {"ok": True, "voi": voi, "rec": pd.DataFrame(rows), "neg": neg,
            "tables": man.get("tables", {}), "fingerprints": man.get("fingerprints", {}),
            "seed": man.get("seed"), "warnings": dec.get("warnings", []),
            "fi_md": fi.read_text(encoding="utf-8") if fi.exists() else "",
            "rr_md": rtext}


st.subheader("11 · Field instruments & illustrative test-cost assumptions")
R = load_instruments()
if not R["ok"]:
    st.info(f"Wind-tunnel rehearsal artifacts not available — {R['reason']}. "
            "Regenerate with `windtunnel\\rehearsal\\generate_instruments.py`.")
else:
    voi, rec = R["voi"], R["rec"]
    tally = rec.verdict.value_counts()
    m1, m2, m3 = st.columns(3)
    m1.metric(f"{len(voi)} illustrative cost assumptions",
              f"{voi['Illustrative cost (M COP)'].sum():.1f} M COP sum",
              help="These are not verified quotations, EVPI/EVSI, or a calculated value-of-information ranking.")
    m2.metric(f"recovery: {int(tally.get('recovered', 0))} of {len(rec)}",
              f"{int(tally.get('partial', 0))} partial, "
              f"{int(tally.get('not_recovered', 0))} not recovered",
              help="Pipeline run on synthetic stand-ins vs ground truth it never sees. "
                   "Pre-declared tolerances (windtunnel/rehearsal/test_recovery.py).")
    m3.metric("synthetic stand-ins",
              f"{sum(t['rows'] for t in R['tables'].values()):,} rows",
              help=f"seed {R['seed']} · generated, never hand-written · no PII, no real org names")
    st.dataframe(voi[["unknown", "cheap_test", "Illustrative cost (M COP)", "resolves"]],
                 width="stretch", hide_index=True,
                 column_config={"cheap_test": st.column_config.TextColumn(width="large"),
                                "resolves": st.column_config.TextColumn(width="large")})
    with st.expander("Recovery test — the pipeline against ground truth it never sees"):
        st.dataframe(rec[["parameter", "truth", "estimate", "tol", "verdict"]],
                     width="stretch", hide_index=True)
        if R["neg"].get("verdict"):
            st.warning("Negative control (does participation build trust, or trust attract "
                       f"participation?): **{R['neg']['verdict']}** — "
                       + " · ".join(R["neg"].get("r", [])), icon=":material/warning:")
    with st.expander("Instrument fingerprints — the biases each stand-in deliberately carries"):
        for _name, _fp in R["fingerprints"].items():
            st.markdown(f"**{_name}** — {_fp}")
    _d1, _d2 = st.columns(2)
    _d1.download_button("FIELD_INSTRUMENTS.md", R["fi_md"], width="stretch",
                        file_name="FIELD_INSTRUMENTS.md", mime="text/markdown")
    _d2.download_button("RECOVERY_RESULTS.md", R["rr_md"], width="stretch",
                        file_name="RECOVERY_RESULTS.md", mime="text/markdown")
    st.caption(
        "Recovery figures are tagged `synthetic_instrument`: they exercise instruments and "
        "pipelines, never calibrate real parameters. The test-cost amounts are separate "
        "illustrative assumptions, not verified quotes or VOI. Full specs: "
        "windtunnel\\rehearsal\\FIELD_INSTRUMENTS.md.")
st.divider()


# ─────────────────────────────────────────────────────────────────────────────
# 12. DOCUMENTATION
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("12 · Method, assumptions & findings")
doc = st.selectbox("Document", [
    "MODEL_ASSUMPTIONS.md", "analysis/embeddings/views/RESULTS.md",
    "analysis/llm_extraction/PROGRESS.md", "analysis/llm_extraction/LANGEXTRACT_SCHEMA.md",
    "analysis/llm_extraction/RESUME.md",
    "hypergraph_nn/README.md", "hypergraph_nn/ISSUES.md",
    "DATA_ISSUES_AND_BLOCKERS.md", "GOVERNANCE_ARCHITECTURE.md",
    "GRAPH_VISUALISATIONS.md", "SYNTHETIC_DB_THEORY_AND_DESIGN.md",
])
p = ROOT / doc
if p.exists():
    st.markdown(p.read_text(encoding="utf-8"), unsafe_allow_html=True)
else:
    st.warning(f"`{doc}` not found.")

st.caption(
    "Built with Streamlit. Data: Work4Progress Colombia API export (platform 2). "
    "Local inference only — no text was sent to a hosted model for the corpus."
)
