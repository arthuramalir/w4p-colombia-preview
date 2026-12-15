# Retrieval and clustering experiment

The models ran locally on the evaluation sample. No production map was rebuilt.

Development/test passages: {'development': 62, 'test': 18}. Group and duplicate-text split checks passed.

## Retrieval

Six Spanish research questions retrieve only held-out test passages. TF-IDF vocabulary is fitted on development passages only.
`retrieval_rankings.csv` records the top five results. `retrieval_review.csv` is a blank bilingual-review worksheet.
Semantic evaluation status: **not_computed_no_reviewed_gold**. No relevance or accuracy is inferred from machine labels.

## Models

- tfidf: computed
- minilm: computed
- e5: not_run_optional_model. Not requested; no weights downloaded.
- bge_m3: not_run_optional_model. Not requested; no weights downloaded.

## Clustering

Fixed KMeans centroids are fitted on development passages. Held-out assignments are compared across three seeds; source concentration and cosine silhouette are diagnostics only.
No theme quality, opinion agreement, population uncertainty or social coalition is established by these numbers.

| Representation | Mean agreement between seeds (ARI) | Held-out cosine silhouette |
|---|---:|---:|
| tfidf/spanish | 0.033 | -0.031 |
| tfidf/spanish_gloss | 0.026 | -0.013 |
| minilm/spanish | 0.342 | -0.114 |
| minilm/spanish_gloss | 0.271 | -0.030 |

These are small-sample diagnostics for this fixed KMeans experiment. They are not an evaluation of the full production Louvain map.

## Representation sensitivity

| Question | Model | Spanish/bilingual top-five Jaccard overlap |
|---|---|---:|
| training_barriers | tfidf | 1.000 |
| training_barriers | minilm | 0.667 |
| care_proposals | tfidf | 1.000 |
| care_proposals | minilm | 0.667 |
| training_actions | tfidf | 0.667 |
| training_actions | minilm | 0.667 |
| credit_barriers | tfidf | 1.000 |
| credit_barriers | minilm | 0.429 |
| market_access | tfidf | 0.667 |
| market_access | minilm | 0.667 |
| support_accounts | tfidf | 0.667 |
| support_accounts | minilm | 0.667 |

Overlap measures whether the same passages were returned; bilingual review is needed to decide which results are better.

## Review

Fill relevance with 0 (irrelevant), 1 (partly relevant) or 2 (direct answer), add reviewer and set review_status to reviewed. Review proposal/performed and speaker-attribution errors as well as topic matches.
All top-five items in a method/query list must be reviewed before precision is computed. Recall and NDCG remain uncomputed without a defined fully judged pool.
