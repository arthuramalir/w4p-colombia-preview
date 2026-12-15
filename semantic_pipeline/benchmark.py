"""Local retrieval experiments and cluster diagnostics; reviewed gold is optional.

Retrieval relevance and semantic cluster quality are deliberately not inferred
from existing machine labels. All model loads are local-only. Production files
are never read as an embedding cache or replaced by this experiment.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
from collections import Counter
from contextlib import contextmanager
from importlib import metadata
from pathlib import Path
from typing import Iterable

import numpy as np

MODELS = {
    "minilm": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "e5": "intfloat/multilingual-e5-base",
    "bge_m3": "BAAI/bge-m3",
}

# Research questions, not relevance labels. English is for the reviewer only.
QUERIES = [
    {"query_id": "training_barriers", "text_es": "Barreras que impiden participar en formaciones y capacitaciones, como cuidados, transporte y horarios.", "question_en": "What barriers to training participation are described?"},
    {"query_id": "care_proposals", "text_es": "Propuestas de servicios de cuidado de niños para facilitar la participación de las mujeres en formación o trabajo.", "question_en": "Which care responses are proposed, rather than already delivered?"},
    {"query_id": "training_actions", "text_es": "Se realizaron capacitaciones y se prestaron servicios de apoyo para participar en ellas.", "question_en": "Which training or access-support actions are reported as performed?"},
    {"query_id": "credit_barriers", "text_es": "Dificultades para acceder al crédito, falta de garantías y plazos de pago que no corresponden al ciclo de cosecha.", "question_en": "What specific obstacles to credit access or repayment are described?"},
    {"query_id": "market_access", "text_es": "Dificultades para vender los productos, conseguir compradores y obtener mejores precios.", "question_en": "What barriers to market access or better prices are described?"},
    {"query_id": "support_accounts", "text_es": "Apoyo familiar o comunitario que permite cuidar a los hijos y participar en actividades de formación o empleo.", "question_en": "Which accounts describe support already helping people participate?"},
]


def _normalise_text(text: str) -> str:
    return re.sub(r"\W+", " ", str(text).casefold()).strip()


def assert_split_integrity(sample: list[dict]) -> dict:
    """Reject group or verbatim-passage leakage before fitting any benchmark."""
    ids, groups, documents, texts = set(), {}, {}, {}
    counts = Counter()
    for row in sample:
        pid, split = row["passage_id"], row["split"]
        if pid in ids:
            raise ValueError(f"Duplicate passage_id: {pid}")
        ids.add(pid)
        if split not in {"development", "test", "dev", "train", "heldout", "held_out"}:
            raise ValueError(f"Unknown split {split!r}")
        split = "test" if split in {"test", "heldout", "held_out"} else "development"
        counts[split] += 1
        for value, seen, name in ((row["leakage_group_id"], groups, "leakage group"),
                                  (row["document_id"], documents, "document"),
                                  (_normalise_text(row["text_es"]), texts, "duplicate text")):
            if not value:
                raise ValueError(f"Empty {name} on {pid}")
            if value in seen and seen[value] != split:
                raise ValueError(f"Cross-split {name}: {value}")
            seen[value] = split
    if not counts["development"] or not counts["test"]:
        raise ValueError("Both development and held-out test passages are required")
    return {"status": "passed", "passages": len(sample), "split_counts": dict(counts),
            "document_groups": len(documents), "leakage_groups": len(groups)}


def input_text(row: dict, representation: str) -> str:
    if representation == "spanish":
        return row["text_es"]
    if representation == "spanish_gloss":
        return " ".join(x for x in (row["text_es"], row.get("gloss_en") or "") if x)
    raise ValueError(f"Unsupported representation {representation}")


def _is_test(row: dict) -> bool:
    return row["split"] in {"test", "heldout", "held_out"}


@contextmanager
def offline_models():
    """Prevent transformers/huggingface model downloads during this experiment."""
    settings = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
                "USE_TF": "0", "USE_FLAX": "0"}
    previous = {name: os.environ.get(name) for name in settings}
    os.environ.update(settings)
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _dense(matrix):
    return matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)


def cluster_diagnostics(vectors: np.ndarray, sample: list[dict]) -> dict:
    """Fit fixed KMeans on development passages; inspect held-out assignments.

    ARI compares random seeds, never machine themes against alleged truth.
    Silhouette is geometric separation in this representation, not validity.
    """
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score, silhouette_score

    x = _dense(vectors)
    development = np.array([not _is_test(row) for row in sample])
    test = ~development
    unique_dev = len(np.unique(x[development], axis=0))
    k = min(6, max(2, int(math.sqrt(int(development.sum())))), unique_dev)
    if k < 2:
        return {"status": "not_computed_insufficient_distinct_development_vectors"}
    assignments = []
    for seed in (7, 42, 101):
        estimator = KMeans(n_clusters=k, n_init=10, random_state=seed)
        estimator.fit(x[development])
        assignments.append(estimator.predict(x[test]))
    labels = assignments[1]
    aris = [adjusted_rand_score(assignments[i], assignments[j]) for i, j in ((0, 1), (0, 2), (1, 2))]
    valid = np.linalg.norm(x[test], axis=1) > 0
    silhouette = None
    if 1 < len(set(labels[valid])) < int(valid.sum()):
        silhouette = float(silhouette_score(x[test][valid], labels[valid], metric="cosine"))
    heldout = [row for row in sample if _is_test(row)]
    clusters = []
    for label in sorted(set(labels.tolist())):
        members = [r for r, assigned in zip(heldout, labels) if assigned == label]
        source_counts = Counter(r["document_id"] for r in members)
        clusters.append({"cluster": int(label), "size": len(members),
                         "distinct_documents": len(source_counts),
                         "largest_document_share": max(source_counts.values()) / len(members),
                         "passage_ids": [r["passage_id"] for r in members[:6]]})
    return {"status": "computed_diagnostic_only", "algorithm": "KMeans",
            "fit_split": "development", "assessment_split": "test", "k_fixed": k,
            "seeds": [7, 42, 101], "n_init": 10,
            "heldout_seed_pair_ari": aris, "heldout_seed_ari_mean": float(np.mean(aris)),
            "heldout_cosine_silhouette": silhouette, "clusters": clusters,
            "semantic_quality": "not_computed_without_independent_review",
            "interpretation": "Seed agreement and silhouette describe geometry; neither establishes coherent concerns or agreement between people."}


def retrieval_rankings(scores: np.ndarray, sample: list[dict], method: str,
                       representation: str, top_k: int = 5) -> list[dict]:
    heldout = [row for row in sample if _is_test(row)]
    if scores.shape != (len(QUERIES), len(heldout)) or not np.isfinite(scores).all():
        raise ValueError("Retrieval score shape or finite-value check failed")
    rows = []
    for query, values in zip(QUERIES, scores):
        order = np.argsort(-values, kind="stable")[:top_k]
        for rank, index in enumerate(order, 1):
            passage = heldout[int(index)]
            rows.append({"query_id": query["query_id"], "question_en": query["question_en"],
                         "query_es": query["text_es"], "method": method,
                         "representation": representation, "rank": rank,
                         "passage_id": passage["passage_id"], "document_id": passage["document_id"],
                         "split": "test", "score": float(values[index]),
                         "candidate_status": "similarity_candidate_unreviewed" if values[index] > 0 else "no_positive_similarity",
                         "text_es": passage["text_es"], "gloss_en": passage.get("gloss_en") or "",
                         "source_voice": passage["source_voice"]})
    return rows


def evaluate_retrieval_judgments(rankings: list[dict], judgments: list[dict], k: int = 5) -> dict:
    """Compute P@k only for completely reviewed top-k lists.

    Relevance 0=irrelevant, 1=partly relevant, 2=directly answers the question.
    No recall/NDCG is reported without an exhaustively judged relevance pool.
    """
    reviewed = {}
    for judgment in judgments:
        if judgment.get("review_status") != "reviewed" or not judgment.get("reviewer"):
            continue
        if judgment.get("split") != "test":
            raise ValueError("Retrieval evaluation accepts held-out test judgments only")
        relevance = judgment.get("relevance")
        if isinstance(relevance, str) and relevance.strip():
            relevance = int(relevance)
        if isinstance(relevance, bool) or relevance not in (0, 1, 2):
            raise ValueError("Reviewed relevance must be 0, 1 or 2")
        key = (judgment["query_id"], judgment["passage_id"])
        if key in reviewed and reviewed[key] != relevance:
            raise ValueError(f"Unadjudicated conflicting judgments: {key}")
        reviewed[key] = relevance
    if not reviewed:
        return {"status": "not_computed_no_reviewed_gold", "precision_at_k": None,
                "reason": "Existing machine tags and draft annotations are not relevance judgments."}
    lists = {}
    for row in rankings:
        if row["rank"] <= k:
            lists.setdefault((row["method"], row["representation"], row["query_id"]), []).append(row)
    values, incomplete = [], 0
    for (method, representation, query_id), rows in sorted(lists.items()):
        if (len(rows) != k or {row["rank"] for row in rows} != set(range(1, k + 1))
                or len({row["passage_id"] for row in rows}) != k
                or any((query_id, row["passage_id"]) not in reviewed for row in rows)):
            incomplete += 1
            continue
        labels = [reviewed[(query_id, row["passage_id"])] for row in rows]
        values.append({"method": method, "representation": representation, "query_id": query_id,
                       f"precision_at_{k}": sum(value > 0 for value in labels) / k})
    return {"status": "computed_on_fully_reviewed_lists" if values else "not_computed_incomplete_judgments",
            "k": k, "complete_lists": len(values), "incomplete_lists": incomplete,
            "results": values, "recall": None, "ndcg": None,
            "reason": "Recall and NDCG require a defined, completely judged relevance pool."}


def _write_csv(path: Path, rows: list[dict], columns: Iterable[str] | None = None):
    if not rows and columns is None:
        return
    fields = list(columns or rows[0].keys())
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_benchmarks(root: Path, sample: list[dict], output: Path,
                   models: Iterable[str] = ("minilm",), judgments: list[dict] | None = None) -> dict:
    """Write held-out retrieval candidates, local model diagnostics and review CSV."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    splits = assert_split_integrity(sample)
    development = [i for i, row in enumerate(sample) if not _is_test(row)]
    test = [i for i, row in enumerate(sample) if _is_test(row)]
    query_texts = [query["text_es"] for query in QUERIES]
    report = {"status": "completed", "scope": "evaluation_sample_only",
              "network": "disabled_for_model_loading", "split_integrity": splits,
              "sample_fingerprint": hashlib.sha256(json.dumps(sample, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
              "retrieval": {}, "clustering": {}, "models": {}}
    report["runtime_versions"] = {}
    for package in ("numpy", "scikit-learn", "sentence-transformers", "torch"):
        try:
            report["runtime_versions"][package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            report["runtime_versions"][package] = None
    rankings = []
    for representation in ("spanish", "spanish_gloss"):
        texts = [input_text(row, representation) for row in sample]
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode", sublinear_tf=True)
        vectorizer.fit([texts[i] for i in development])
        vectors = vectorizer.transform(texts)
        scores = cosine_similarity(vectorizer.transform(query_texts), vectors[test])
        rankings.extend(retrieval_rankings(scores, sample, "tfidf", representation))
        report["clustering"][f"tfidf/{representation}"] = cluster_diagnostics(vectors, sample)
    report["models"]["tfidf"] = {"status": "computed", "fit_split": "development", "parameters": {"ngram_range": [1, 2], "strip_accents": "unicode", "sublinear_tf": True}}
    for name in MODELS:
        if name not in models:
            report["models"][name] = {"status": "not_run_optional_model", "model_id": MODELS[name], "reason": "Not requested; no weights downloaded."}
            continue
        try:
            with offline_models():
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer(MODELS[name], local_files_only=True, device="cpu")
                # Limit CPU fan-out on this small evaluation set.
                import torch
                torch.set_num_threads(min(4, max(1, torch.get_num_threads())))
                query_prefix = "query: " if name == "e5" else ""
                qvec = model.encode([query_prefix + text for text in query_texts], normalize_embeddings=True, show_progress_bar=False)
                model_info = {"status": "computed", "model_id": MODELS[name], "local_files_only": True,
                              "max_seq_length": int(model.max_seq_length), "representations": {}}
                model_info["config_commit_hash"] = getattr(model[0].auto_model.config, "_commit_hash", None)
                for representation in ("spanish", "spanish_gloss"):
                    texts = [input_text(row, representation) for row in sample]
                    prefix = "passage: " if name == "e5" else ""
                    token_lengths = [len(model.tokenizer.encode(prefix + text, truncation=False)) for text in texts]
                    vectors = np.asarray(model.encode([prefix + text for text in texts], normalize_embeddings=True,
                                                      batch_size=16, show_progress_bar=False), dtype=np.float32)
                    if len(vectors) != len(sample) or not np.isfinite(vectors).all():
                        raise ValueError("Embedding alignment/finite check failed")
                    scores = qvec @ vectors[test].T
                    rankings.extend(retrieval_rankings(scores, sample, name, representation))
                    report["clustering"][f"{name}/{representation}"] = cluster_diagnostics(vectors, sample)
                    model_info["representations"][representation] = {
                        "shape": list(vectors.shape), "truncated_inputs": sum(n > model.max_seq_length for n in token_lengths),
                        "token_length_max": max(token_lengths), "ordered_passage_ids": [r["passage_id"] for r in sample],
                        "vectors_sha256": hashlib.sha256(vectors.tobytes()).hexdigest()}
                report["models"][name] = model_info
                del model
        except Exception as error:
            report["models"][name] = {"status": "unavailable_or_failed", "model_id": MODELS[name],
                                      "error": f"{type(error).__name__}: {error}", "download_attempted": False}
    report["retrieval"]["semantic_evaluation"] = evaluate_retrieval_judgments(rankings, judgments or [])
    report["retrieval"]["candidate_rows"] = len(rankings)
    report["retrieval"]["top_k"] = 5
    report["retrieval"]["assessment_split"] = "test"
    # Neighbour overlap is representation sensitivity, not which method is correct.
    overlap = []
    for query in QUERIES:
        for method in ("tfidf", *models):
            a = {r["passage_id"] for r in rankings if r["query_id"] == query["query_id"] and r["method"] == method and r["representation"] == "spanish"}
            b = {r["passage_id"] for r in rankings if r["query_id"] == query["query_id"] and r["method"] == method and r["representation"] == "spanish_gloss"}
            if a and b:
                overlap.append({"query_id": query["query_id"], "method": method, "top5_jaccard": len(a & b) / len(a | b)})
    report["retrieval"]["spanish_vs_bilingual_overlap"] = overlap
    _write_csv(output / "retrieval_rankings.csv", rankings)
    unique = {}
    for row in rankings:
        key = (row["query_id"], row["passage_id"])
        unique.setdefault(key, {k: row[k] for k in ("query_id", "question_en", "query_es", "passage_id", "document_id", "split", "text_es", "gloss_en", "source_voice")})
    review_rows = [{**row, "relevance": "", "reviewer": "", "review_status": "unreviewed", "notes": ""} for row in unique.values()]
    _write_csv(output / "retrieval_review.csv", review_rows)
    (output / "benchmark_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Retrieval and clustering experiment", "", "The models ran locally on the evaluation sample. No production map was rebuilt.", "",
             f"Development/test passages: {splits['split_counts']}. Group and duplicate-text split checks passed.", "",
             "## Retrieval", "", "Six Spanish research questions retrieve only held-out test passages. TF-IDF vocabulary is fitted on development passages only.",
             "`retrieval_rankings.csv` records the top five results. `retrieval_review.csv` is a blank bilingual-review worksheet.",
             f"Semantic evaluation status: **{report['retrieval']['semantic_evaluation']['status']}**. No relevance or accuracy is inferred from machine labels.", "",
             "## Models", ""]
    for name, details in report["models"].items():
        lines.append(f"- {name}: {details['status']}" + (f". {details.get('reason', details.get('error', ''))}" if details.get("reason") or details.get("error") else ""))
    lines.extend(["", "## Clustering", "", "Fixed KMeans centroids are fitted on development passages. Held-out assignments are compared across three seeds; source concentration and cosine silhouette are diagnostics only.",
                  "No theme quality, opinion agreement, population uncertainty or social coalition is established by these numbers.", "",
                  "| Representation | Mean agreement between seeds (ARI) | Held-out cosine silhouette |",
                  "|---|---:|---:|"])
    for name, details in report["clustering"].items():
        ari = details.get("heldout_seed_ari_mean")
        silhouette = details.get("heldout_cosine_silhouette")
        if ari is not None:
            lines.append(f"| {name} | {ari:.3f} | {silhouette:.3f} |" if silhouette is not None else f"| {name} | {ari:.3f} | not computed |")
    lines.extend(["", "These are small-sample diagnostics for this fixed KMeans experiment. They are not an evaluation of the full production Louvain map.", "",
                  "## Representation sensitivity", "", "| Question | Model | Spanish/bilingual top-five Jaccard overlap |", "|---|---|---:|"])
    for row in overlap:
        lines.append(f"| {row['query_id']} | {row['method']} | {row['top5_jaccard']:.3f} |")
    lines.extend(["", "Overlap measures whether the same passages were returned; bilingual review is needed to decide which results are better.", "",
                  "## Review", "", "Fill relevance with 0 (irrelevant), 1 (partly relevant) or 2 (direct answer), add reviewer and set review_status to reviewed. Review proposal/performed and speaker-attribution errors as well as topic matches.",
                  "All top-five items in a method/query list must be reviewed before precision is computed. Recall and NDCG remain uncomputed without a defined fully judged pool."])
    (output / "benchmark_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--models", nargs="*", choices=list(MODELS), default=["minilm"])
    parser.add_argument("--judgments", type=Path)
    args = parser.parse_args()
    sample = [json.loads(line) for line in args.sample.read_text(encoding="utf-8").splitlines() if line.strip()]
    judgments = list(csv.DictReader(args.judgments.open(encoding="utf-8-sig"))) if args.judgments else []
    report = run_benchmarks(Path.cwd(), sample, args.output_dir, args.models, judgments)
    print(json.dumps({"models": report["models"], "evaluation": report["retrieval"]["semantic_evaluation"]}, indent=2))


if __name__ == "__main__":
    main()
