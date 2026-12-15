# Model assumptions and sources

**Status:** living document. Every assumption the opinion-dynamics model rests on,
with its justification, what breaks if it is wrong, and the source it came from.

**Last updated:** 2026-10-21
**Reviewed for project scope:** 2026-10-26. This register covers the opinion-dynamics model and assumptions reused by the wind-tunnel skeleton; it is not the employment-outcome or financial-cost register. See [`docs/PROJECT_STATUS_AND_NEXT_STEPS.md`](docs/PROJECT_STATUS_AND_NEXT_STEPS.md) for current cross-project priorities.
**Owner note:** items marked **⚠ UNVERIFIED** are load-bearing and have *not* been
checked against a primary source. Do not cite them in the proposal until they are.

---

## 0. How to read this file

Each assumption has:

- **A-##** — stable ID, use it in code comments and in the proposal
- **What we assume**
- **Why** — the justification
- **If wrong** — the failure mode, and whether it is detectable
- **Status** — verified / unverified / decision

The proposal should only lean on **Verified** items. **Decision** items are choices
we made that are defensible but not compelled by evidence — say so if asked.

---

## 1. Sources

### 1.1 Verified against a primary source

| # | Source | What we checked | Result |
|---|---|---|---|
| **S1** | Parsegov, Proskurnikov, Tempo & Friedkin (2017). *Novel Multidimensional Models of Opinion Dynamics in Social Networks.* IEEE TAC 62(5): 2270–2285. arXiv:1505.04920 | Existence, venue, equation form, stability theorem, estimation method | **Confirmed.** 560 citations. Read in full. |
| **S2** | Boutyline (2017). *Improving the Measurement of Shared Cultural Schemas with Correlational Class Analysis.* Sociological Science 4: 353–393. DOI 10.15195/v4.a15 | Existence, authorship, venue | **Confirmed, but misattributed by the research report** — see §1.3 |
| **S3** | Neal, Domagalski & Sagan. *Backbone 3.0* R package; and `brianckeegan/networkx_backbone` Python port | Existence, Python availability | **Confirmed.** The Python port covers `sdsm`, `fdsm`, `bicm`, `disparity`, `mlf`, `lans`, `fastball`, fixed-margin variants |

### 1.2 Sources verified 2026-10-13

All six items previously marked ⚠ UNVERIFIED have now been checked against primary
sources. **All six are real.** Two came with citation corrections, and one (U4) is
only *partly* confirmed — see the note.

| # | Source | Verified |
|---|---|---|
| **U1** | Lempert, Popper & Bankes (2003). *Shaping the Next One Hundred Years: New Methods for Quantitative, Long-term Policy Analysis.* RAND, MR-1626. **XLRM** is from Chapter 4 | ✅ **Confirmed.** DMDU's canonical founding text. Note: **2003**, not 2007 — the RAND-hosted PDF is a later reprint and is the likely source of the misdating |
| **U2** | Kwakkel (2017). *The Exploratory Modeling Workbench: An open source toolkit for exploratory modeling, scenario discovery, and (multi-objective) robust decision making.* Environmental Modelling & Software. `pip install ema_workbench` | ✅ **Confirmed.** Python, pip-installable, actively used in published work. Implements **both PRIM and CART** |
| **U3** | PRIM — Patient Rule Induction Method, Friedman & Fisher. In EMA Workbench as `ema_workbench.analysis.prim` | ✅ **Confirmed.** Cited both 1998 and 1999 across the literature (tech report vs conference paper). CART is Breiman et al. (1984) |
| **U4** | Structural / model-form uncertainty as a recognised DMDU category | ⚠ **Category confirmed; specific attribution NOT confirmed** — see below |
| **U5** | Martins (2008). *Continuous opinions and discrete actions in opinion dynamics problems.* Int. J. Mod. Phys. C **19**: 617–624. arXiv:0711.1199 | ✅ **Confirmed.** Real, 416+ citations, still actively extended (EPJ B 2020, Physica A 2014) |
| **U6** | Weighted-median opinion dynamics — **Mei, Mou, Proskurnikov & Tembine (2022)**. *Micro-foundation of opinion dynamics: rich consequences of weighted-median mechanism.* Phys. Rev. Research **4**: 023213 | ✅ **Confirmed, but misattributed by the report** — see below |

**U4 — what is and is not established.** Structural uncertainty as a *category* is
well attested: Srikrishnan et al. (2022, *Earth's Future*) define it explicitly, Few
et al. (2023, *Frontiers in Climate*) call for greater attention to it in DMDU
applications, Auping (2018, TU Delft) treats it in exploratory modelling. So the
*concept* the outer loop rests on is solid.

What I could **not** confirm is the report's specific claim that this is resolved by
an outer loop "as established by Kwakkel, Pruyt, and Jaxa-Rozen." I found Kwakkel &
Jaxa-Rozen (2016) on scenario discovery, and structural uncertainty handled by
switchable model variants in practice, but **no single canonical paper by that
author-trio establishing the outer-loop treatment.** Cite Srikrishnan et al. (2022)
and Few et al. (2023) for the category; describe the outer loop as *our* design
choice, not as someone's established method.

**U6 — corrected attribution.** The report described "Weighted-Median Dynamics for
Ordered Options, established for discrete and ordinal choices" with no authors. The
actual paper is Mei, Mou, Proskurnikov & Tembine (2022), *Phys. Rev. Research* 4:023213,
plus a 2026 SIAM J. Appl. Dyn. Syst. follow-up. Note it is a **micro-foundation for
opinion dynamics generally** — it resolves the bounded-confidence problem — not a
purpose-built ordinal-scale model as the report implied. Usable for your ordinal case,
but cite it for what it actually claims.

### 1.3 Corrections to the deep-research report

The correction table moved to `MODEL_ASSUMPTIONS_HISTORY.md` (2026-10-21), so this
file shows only the current state. The corrections themselves still stand — nothing
in §2 depends on the report's original wording.

---

## 2. The opinion model

### 2.1 Base dynamics — **Verified (S1)**

The scalar Friedkin-Johnsen model:

```
x(k+1) = Λ W x(k) + (I − Λ) u,      x(0) = u
```

- `W` row-stochastic, the interpersonal influence network
- `Λ = diag(λ_i)` susceptibility, `0 ≤ λ_i ≤ 1`
- `u = x(0)` the *prejudices* — initial opinions never fully forgotten

### 2.2 Multidimensional extension — **Verified (S1, eq. 17)**

For `m` interdependent issues, opinions become vectors `x_i(k) ∈ R^m`:

```
x_i(k+1) = λ_ii · C · Σ_j w_ij x_j(k) + (1 − λ_ii) · u_i
```

**`C ∈ R^{m×m}` is the MiDS matrix** (multi-issues dependence structure). The paper's
own words: *"c_pq is a contribution of the qth issue of the leader's opinion to the
pth issue of the follower's one."*

**`C` multiplies on the LEFT of the column-vector averaged opinion.** If you write it
in row-major matrix form, that is `X(k+1) = Λ W X(k) Cᵀ + (I−Λ)U` — note the transpose.
Getting this wrong inverts every directional coupling and raises no error.

### 2.3 Stability — **Verified (S1, Theorem 2, Remark 2)**

> The model is stable (i.e. `ΛW ⊗ C` is Schur stable) **if and only if**
> `ρ(ΛW) · ρ(C) < 1`.
>
> More permissively: the system remains stable whenever `ρ(C) < ρ(ΛW)⁻¹`.

Because `ρ(A ⊗ B) = ρ(A)ρ(B)`, this is the same condition as stated.

### 2.4 Interval invariance — **Verified (S1, Remark 1)**

> If `C` is **row-stochastic**, then `x_i^j(k) ∈ [a,b]` for all `k`, whenever
> `u_i^j ∈ [a,b]`.

This is the property that keeps opinions on the ordinal `[-2,+2]` scale. It requires
`C` row-stochastic, which requires **all entries of `C` non-negative**. This is why we
do not encode issue conflict as a negative entry (A-06).

---

## 3. Assumptions

### A-01 — The 14 substantive issues are the opinion dimensions
**Status: Decision**

`unmapped` (160 of 2,004 claims, 8%) is a coding residual, not a topic. Agents do not
hold an opinion on it. The opinion space is therefore **14-dimensional**, not 15.

**Why:** an agent cannot have a stance toward "unmapped".
**If wrong:** minor — including it would add a noise dimension that couples to nothing.
**Note:** this is the taxonomy whose separation we measured as ~zero (silhouette 0.014,
§4). Keeping it is a legibility choice, defended by A-03, not an empirical finding.

### A-02 — We parameterise `C` rather than estimate it
**Status: Decision — this is the load-bearing choice of the whole model**

```
C(α) = (1 − α) · I + α · K,        α ∈ [0,1]
```

**Why not estimate `C`:** S1 §VIII gives a finite-horizon and an infinite-horizon
estimator for `C`. Both require **repeated measures of the same agents across T rounds
of conversation**. We have a static document corpus. The paper's own method does not
apply, and deriving `C` from sentence-embedding geometry — as the research report
proposed — has no methodological precedent behind it.

**Why this form:** a free row-stochastic `C` has `14 × 13 = 182` free parameters. This
form has **one** (`α`), with `K` fixed from data. It is sweepable in the QOL outer loop.

**Limits of the form:** `C(α)` cannot express directionality beyond what `K` carries —
and `K` carries none (A-05). It can only express *strength* of coupling, not *shape*
of asymmetry. That is a real restriction and should be stated in the proposal.

**If wrong:** if issue coupling is strong and asymmetric in a way this form cannot
represent, the model will understate directional drift between issues. Detectable by
comparing against the free-`C` case on a small subsample.

### A-03 — Legibility outranks empirical separation
**Status: Decision — and contested**

We keep the hand-built 14-value taxonomy for reporting, rather than switching to the
Louvain communities, because:

- Louvain communities are unlabelled blobs requiring re-interpretation at every
  presentation. "Community 7" means nothing to a funder or a community partner.
- The discovered communities are real (silhouette 0.067 vs issue 0.014; each draws from
  18–46 distinct PDFs) but carry no stakeholder-legible names.

**The cost, stated honestly:** the taxonomy's categories are **not independent and not
separated** in the embedding space. Treating them as independent opinion axes would be
mis-specified. A-02 is partly the compensation for this: `C(α)` lets issues co-move
without pretending they are independent, while keeping the labels.

**If wrong:** if the Louvain structure is what actually drives opinion dynamics, the
model's issue dimensions will not correspond to the real coalitions. This is exactly
the outer-loop structural uncertainty we cannot resolve (A-08).

### A-04 — `K` measures the discursive field, not cognition
**Status: Verified — and this is the honest core of the design**

`K` is built from claim co-occurrence within API records. Under the two-layer
architecture, the 2,004 claims are the **discursive field** — the exogenous signal
pool `Z(k)`. So `K` measures *"which issues the institution discusses together"*.

**It is not claimed to measure how residents' opinions are cognitively coupled.**
That quantity is `α`, and `α` is unknown. That is why `α` is swept and `K` is fixed.

**If wrong:** if someone reads `K` as a cognitive coupling matrix, they will think we
measured something we explicitly did not. The two-layer separation exists precisely to
prevent this — the same reasoning that forbids inferring psychological traits from
institutional prose (A-07) forbids inferring cognitive coupling from it.

### A-05 — `K`'s directionality is an artifact and carries no structural information
**Status: Verified — measured, not assumed**

This was discovered while building `K`, and it is a negative result worth recording.

`K` looks asymmetric: asymmetry `|K−Kᵀ|/|K| = 0.432`. Tempting loadings appear, e.g.
`turismo → gobernanza 0.155` vs `gobernanza → turismo 0.089`.

**That asymmetry is manufactured, not found.** Because `K = D⁻¹S` with `S` symmetric,
we have exactly `K_pq / K_qp = R_q / R_p` where `R` is the row-sum (prevalence) vector.
We fit `log(K_pq/K_qp) = log r_q − log r_p` across all 91 issue pairs by least squares:

```
residual : max 6.66e-16   (machine precision)
rank     : 13 of 13       (full — fully explained by one prevalence vector)
Spearman(recovered r, raw claim count) = 0.8022
```

**Conclusion:** the directionality is entirely explained by issue prevalence. Dropping
the smallest issues reduces asymmetry from 0.432 to 0.242, and the residual loadings
among well-sampled issues (`juventud → formacion 0.132` vs `formacion → juventud 0.066`)
are the same prevalence ratio resurfacing.

**And this is not fixable by a different normalisation.** Any conditional-probability
construction `P(q|p)` vs `P(p|q)` is symmetric up to the same prevalence rescaling.
**Co-occurrence cannot yield directional coupling by any route.**

**Consequence for the model:** `C(α)`'s asymmetry is a prevalence statement, not a
structural one. Do not interpret a directional `C` entry as a discovered asymmetry in
how issues relate. If genuine directional coupling matters to the research question,
it must come from a different data source — longitudinal elicitation, or the 65
perception records — not from this corpus's co-occurrence structure.

### A-06 — No negative entries in `C`
**Status: Decision — compelled by A-04/S1-Remark-1**

The research report wanted `c_turismo,agro < 0` to represent conflict between tourism
expansion and agricultural land use. We do not do this.

**Why:** negative entries break row-stochasticity, which breaks interval invariance
(§2.4), which pushes opinions off the `[-2,+2]` scale. Stability would survive
(Remark 2's spectral bound admits negative `C`); the *scale* would not.

**Alternative adopted:** express conflict as *asymmetric positive* loading — agro loads
strongly on turismo, turismo weakly on agro. This preserves the scale. It also
happens to be the only option available, since A-05 shows we cannot measure genuine
directional asymmetry from this corpus anyway.

**If wrong:** genuine oppositional dynamics between issues ("tourism harms agriculture")
are not representable. This is a real limitation of the ordinal-scale choice and should
be acknowledged in the proposal, not hidden.

### A-07 — Psychological traits come only from the 65 perception records
**Status: Decision — methodologically compelled**

The PDFs contain **zero** speaker-attributed speech: 0 `«…»` spans, 0 first-person
participant accounts, 0 verbatim quoted speech, 8 `señaló`/`indicó` reporting verbs,
247 `la comunidad`. They are consolidated institutional prose.

Inferring `λ_i`, stubbornness or radicalism from that text would commit both an
ecological fallacy and a reification fallacy. Traits are therefore calibrated **only**
from the 65 person-level perception records, then hierarchically sampled to
`N = 250–500`.

**Known bias:** the 65 records are 52 women / 13 men, all Necoclí. Database entries were created in 2026; source listening dates include
2024 and 2026 (63 dated, 2 undated). They do
not represent Urabá's demographic variance. Mitigation: hyperparameters are varied in
the outer loop rather than fixed. **This mitigation is partial, not complete.**

### A-08 — Model-structure uncertainty is real and unresolved
**Status: Verified — the category is established; our treatment is our own**

The choice among issue-taxonomy / Louvain-community / continuous-PC opinion dimensions
is an uncertainty about the *model's structure*, not its parameters. Structural or
model-form uncertainty is a recognised category in the DMDU literature
(Srikrishnan et al. 2022, *Earth's Future*; Few et al. 2023, *Frontiers in Climate*).

**Attribution caution:** the deep-research report credited this outer-loop treatment to
"Kwakkel, Pruyt, and Jaxa-Rozen." **That specific attribution could not be confirmed.**
Cite Srikrishnan and Few for the *category*, and present the outer loop over model
structure as **our design choice** — which it is.

**What is certain regardless:** the choice matters empirically — issue silhouette 0.014,
Louvain 0.067, and the two disagree (NMI 0.289). A conclusion that survives all three
codings is robust. One that flips is not a finding.

### A-09 — Network `W` is inferred from documentary affiliation, not observed
**Status: Planned — not yet built**

No observed social ties exist in the corpus. Plan: bipartite actor↔document incidence,
project, filter with the Stochastic Degree Sequence Model (S3), apply spatial gravity
decay, row-normalise. Then propagate `α`-like uncertainty over the backbone significance
threshold and the spatial scale through the outer loop.

**If wrong:** if the inferred topology is badly wrong, results conditioned on it are
wrong in ways the ensemble may not reveal, since the ensemble samples *around* the
inference rather than questioning it.

### A-10 — Agents are people; records are evidence about people
**Status: Decision — methodologically compelled**

KTool records are **not** agents. They are evidence about agents. Conflating them
commits reification. The 2,004 claims are the environmental signal `Z(k)`; the agent
population is synthetic and separate.

---

## 4. Measured facts these assumptions rest on

Recorded so the assumptions can be re-examined if the underlying numbers change.

| Fact | Value | Source |
|---|---|---|
| Claims extracted | 2,004 distinct (from 2,063 parsed) | `semantic_evidence.csv` |
| Verbatim verification | 100% — 1,661 exact, 402 whitespace-normalised, 0 malformed | `MERGE_REPORT.md` |
| PDFs with speaker-attributed speech | **0** | corpus audit |
| silhouette(issue) in 384-d cosine space | **0.014** | `views/RESULTS.md` |
| silhouette(Louvain community) | 0.067 | `views/RESULTS.md` |
| PCA PC1+PC2 explained variance | 11.1% | `views/RESULTS.md` |
| Louvain communities — NMI with issue | 0.289 | `views/RESULTS.md` |
| Each community spans | 18–46 distinct PDFs | `views/RESULTS.md` |
| Local vs Gemini top-10 neighbour overlap | **0.393** (60% disagreement) | `build_embeddings.py` |
| `K` row-stochasticity deviation | max `\|rowsum−1\|` = 2.22e-16 | `coupling_meta.json` |
| `ρ(C(α))` over α ∈ [0,1] | exactly 1.0 | `coupling_meta.json` |
| `K` asymmetry — provenance test | residual 6.66e-16, rank 13/13 → **artifact** | `coupling_meta.json` |
| `K` agreement, records vs PDFs | Pearson **0.9880** on off-diagonals | `coupling_meta.json` |
| `K` agreement, smoothing 0.5 vs 0.0 | Pearson **0.9996** | `coupling_meta.json` |
| Claims with resolved zone | 1,540 / 2,004 (76.8%) | `build_embeddings.py` |
| Perception records | 65 (52 women, 13 men), all Necoclí; 2026 entry timestamps, source dates in 2024/2026 | `raw/perceptions.json` |

---

## 5. How to state this — what the evidence supports

Each guardrail ties to the assumption it comes from. This is what the evidence
actually supports, in the wording to use:

- **The 14 opinion dimensions are the programmatic issues, kept for legibility**, with
  the coupling matrix letting them co-move rather than treating them as independent
  (A-01, A-03 — silhouette 0.014: they are *not* empirically separate clusters).
- **Issue coupling strength is an explicit unknown**, swept as a parameter — the corpus
  cannot identify it (A-02). `C` was never estimated or measured from the text, and the
  paper's own estimator does not apply to this data.
- **`K` carries no direction.** Its apparent asymmetry is a prevalence artifact, fully
  explained by claim counts (A-05) — directional coupling must never be read out of it.
- **The institutional corpus is modelled as an informational environment**, separate
  from the agent population, specifically to avoid inferring individual psychology from
  institutional prose (A-04).
- **Outcomes are classified qualitatively across an ensemble**, never averaged into a
  point forecast.
- **Every citation is a source verified against a primary source** (§1.1–§1.2);
  U1–U6 were read and verified 2026-10-13.

---

## 6. Open items

| ID | Item | Blocks |
|---|---|---|
| A-08 | ~~Verify DMDU structural-uncertainty framing~~ — **done 2026-10-13.** Category confirmed (Srikrishnan 2022; Few 2023). Report's "Kwakkel/Pruyt/Jaxa-Rozen" attribution **not** confirmed — present outer loop as our own design | — |
| U1–U3 | ~~Read Lempert/Kwakkel; confirm EMA Workbench, PRIM~~ — **done 2026-10-13.** All confirmed. Lempert is **2003**, not 2007. EMA Workbench: `pip install ema_workbench`, has both PRIM and CART | — |
| U5/U6 | ~~Read Martins CODA~~ — **done 2026-10-13.** CODA confirmed (Martins 2008, IJMP C 19:617–624). Weighted-median corrected to **Mei et al. 2022**, Phys. Rev. Research 4:023213. Remaining phrasing caution: keep U4's author attribution and U6's characterisation precise when citing | — |
| A-09 | Build `W` via backbone extraction (`networkx_backbone`, SDSM available in Python) | Any simulation run |
| — | LangExtract validation on 3–4 PDFs — **never run**, and now **lower priority**: the completed extraction output has 100% verbatim verification, a distinct check from LangExtract's `char_interval` grounding | Consider only for future data refreshes |
| — | PII: 2 real full names in `raw/perceptions.json`. Prefer emitting `clean/perceptions.json` over editing `raw/` in place, to preserve the provenance chain | Data release |
| — | Rotate 2 OpenRouter keys in `RESSOURCES/api_key.md` + Gemini key in `.env` | Security |
