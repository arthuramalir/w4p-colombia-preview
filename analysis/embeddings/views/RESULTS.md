# Semantic space — build results and findings

**Snapshot report:** findings from the saved embedding build. These describe
the analysed corpus and model outputs; they do not establish population
opinions or causal relationships. See the
[`project status`](../../../docs/PROJECT_STATUS_AND_NEXT_STEPS.md) for current
priorities.

Built and verified on 2,026-10-13. All four views are in `views/`.

## A bug that silently corrupted the first run

`google-genai`'s `models.embed_content()` does **not** batch. Passing a list of
strings treats that list as the *parts of a single document* and returns **one**
embedding, not many. My first version assumed batching and `zip`-ed the results
onto the claims positionally.

It produced exactly 125 vectors for 1,998 texts — 1998/16 = 124.9, matching the
batch size of 16. Every vector was attached to the wrong claim. Nothing raised;
the numbers looked plausible. It was caught only because the cache entry count
didn't match the expected count.

**Any langextract-adjacent or Gemini embedding code that passes a list to
`embed_content` is wrong.** The correct call is one per text.

## Local vs hosted embeddings: they disagree materially

| | MiniLM-L12-v2 (local) | gemini-embedding-2 |
|---|---|---|
| dims | 384 | 768 |
| 200 claims | 8.9s | 89s (rate-limited) |
| 2,004 claims | ~72s | ~15 min, throttled repeatedly |
| reproducible | yes, pinned weights | depends on Google |

Agreement between them on the same 200 claims:

- Spearman on pairwise cosine similarities: **0.591**
- mean top-10 neighbour overlap: **0.393**

They share structure but disagree about **60% of nearest neighbours**. Neither is
wrong. Consequence: **the choice of embedding model materially shapes the space
you see.** Any structural claim should be checked for stability across both.

Local was chosen for speed, zero rate limits, and reproducibility.

## Verification

| check | result |
|---|---|
| shape | (2004, 384) |
| L2 norms | min 1.0000 max 1.0000 |
| NaN / zero vectors | none |
| rows match index | yes |
| duplicate sentence, same gloss | cosine 1.000000 |
| duplicate sentence, different gloss | 0.965 — expected, gloss disambiguates |
| "distinct" sentences with cosine 1.0 | whitespace variants of the same sentence on different pages — correct, and legitimately not deduped since provenance differs |

Issue vocabulary coverage: **1,844 / 2,004 (92.0%)** mapped to the controlled
14-value list. Zone resolved for 1,540 / 2,004 (76.8%); the 464 unresolved are
concentrated in `session-listenings` (329) and `guides` (93), whose raw records
don't carry a zone relation.

---

# The finding that matters

**The 14-value issue taxonomy has essentially zero separation in the embedding
space.**

| measure | value |
|---|---|
| silhouette(issue), cosine, 384-d | **0.014** (0 = no separation) |
| silhouette(Louvain community) | 0.067 |
| PCA PC1+PC2 explained variance | **11.1%** |

Issue tightness (mean cosine of each claim to its own issue centroid):

```
salud              n=  4  0.722   <- n=4, meaningless
genero             n=109  0.656
juventud           n= 51  0.656
etnicidad          n= 13  0.654
territorio         n= 27  0.625
financiacion       n=123  0.615
ambiente           n=140  0.611
formacion          n=183  0.595
turismo            n=221  0.592
empleo             n=180  0.581
comercializacion   n=212  0.577
agro               n=172  0.573
gobernanza         n=323  0.560
infraestructura    n= 86  0.524
```

Everything sits between 0.52 and 0.66. Nothing is coherent. In the PCA view the
issue ellipses overlap almost completely, and the first two components explain
only 11.1% of variance — there is no dominant low-dimensional axis along which
these categories separate.

`03_centroids.png` (UMAP) looks more structured than `03b_centroids_pca.png`.
That structure is **UMAP inventing it**. The linear projection is the honest one.

## But the Louvain communities are real, and not a document artifact

| NMI between community and | score |
|---|---|
| issue | **0.289** |
| source_pdf | 0.181 |
| claim_type | 0.088 |
| source_endpoint | 0.076 |
| zone | 0.042 |

Community purity against issue averages 0.450. The 13 communities range from 44
to 263 claims, none a singleton.

Critically, **the communities are not just "claims from the same PDF near each
other"**:

- each community draws from **18–46 distinct PDFs**
- page ranges within a community span **0–63**

So they cut across documents. Something real is being detected that the theme
taxonomy does not capture.

## What this means for the opinion-dynamics model

The `issue` field was intended to be the **issue dimension** on which agents hold
opinions. This result says that axis is not the natural axis of variation in this
corpus — it is a coding convenience imposed from outside, and the embeddings do
not support it as a structural division.

Two consequences worth taking seriously:

1. **Opinion dimensions should be learned, not assumed.** The Louvain communities
   or the embedding principal components are better candidates for the issue
   space than the hand-built 14-value vocabulary. NMI 0.289 shows the theme tags
   and the discovered structure are related but far from the same.

2. **This is exactly the situation QOL is for.** The choice between "opinions are
   organised by theme" and "opinions are organised by something else" is an
   uncertainty about the model's structure, not a nuisance. Sample over both and
   report how much the qualitative outcome changes. A conclusion that survives
   both codings is robust; one that flips is not a finding.

## View inventory

| file | what it shows | note |
|---|---|---|
| `01_scatter_issue.html` | UMAP, coloured by issue, hover for quote + gloss | interactive |
| `02_communities.html` | k-NN graph, Louvain communities, edges cosine > 0.45 | the "hypermap" |
| `03_centroids.png` | UMAP, 0.9σ covariance ellipses, de-overlapped labels | flattering, see caveat |
| `03b_centroids_pca.png` | PCA, same ellipses | **the honest figure** |
| `04_alluvial.html` | issue → claim_type → modality | 27 nodes, 126 links |
| `community_assignments.csv` | claim_id → community | for downstream use |
| `_umap2d.npy` | 2-d coordinates | reuse without re-running UMAP |

## Known limitations

- `stance` and modelled `issue` are **langextract schema fields that do not exist
  yet**. The alluvial uses `modality` in place of `stance`; the scatter uses the
  theme-derived 14-value vocabulary. Re-run once langextract output lands.
- Two labels still collide in the centroid figures (`territorio`/`financiacion`
  in A, `comercializacion`/`infraestructura` in B). The de-overlap walk is
  greedy and gives up after 60 iterations.
- `unmapped` (160 claims) is shown as a category but is a residual, not a topic.
- All 2,004 claims come from 56 PDFs spanning 2024–2026 across two zones. The
  zone split (1,424 Necoclí / 103 Cartagena / 13 Bogotá / 464 none) is heavily
  unbalanced, so zone-conditioned structure should not be over-read.
