"""Read saved automatic runs and form geometric candidate perspective groups.

No function reads the hand-authored perspective file. Group labels are exact
member readings, not generated summaries, stakeholder positions or agreement.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .extraction_schema import validate_extraction

ROOT = Path(__file__).resolve().parents[1]
AUTO = Path("analysis/semantic_evaluation/automatic")
SAMPLE = Path("analysis/semantic_evaluation/passages.jsonl")
METHOD_FILES = {"llm": "llm.jsonl", "hyperbase": "hyperbase.jsonl", "lexical": "lexical.jsonl"}
GROUP_COLUMNS = ["cluster", "label", "propositions", "passages", "sources"]
ROW_COLUMNS = ["method", "extraction_method", "passage_id", "id", "reading_en", "subject_en", "relation_en", "object_en",
               "role", "event_status", "attribution", "negated", "negation_en", "conditions_en", "time_en", "evidence",
               "source_unit", "source_kind", "document_id", "source_voice", "source_pdf", "viewer_page",
               "source_field", "source_record_keys", "source_identity_status", "result_status", "source_text_sha256"]


def _safe_directory(root: Path, run_id: str) -> Path:
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", run_id):
        raise ValueError("Invalid automatic run ID")
    base = (Path(root) / AUTO).resolve()
    directory = (base / run_id).resolve()
    if directory.parent != base:
        raise ValueError("Automatic run directory escapes its workspace")
    return directory


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def list_runs(root: Path = ROOT) -> list[dict]:
    """List readable run manifests, retaining actual lifecycle statuses."""
    base = Path(root) / AUTO
    if not base.exists():
        return []
    rows = []
    for directory in base.iterdir():
        if not directory.is_dir():
            continue
        try:
            safe = _safe_directory(root, directory.name)
            manifest = _read_json(safe / "manifest.json")
            if not isinstance(manifest, dict):
                continue
        except (OSError, ValueError, TypeError):
            continue
        rows.append(dict(manifest, run_id=directory.name))
    return sorted(rows, key=lambda row: row["run_id"], reverse=True)


def fingerprint_runs(root: Path = ROOT) -> str:
    """Invalidate display caches on current sample, pointer or artifact changes."""
    root = Path(root)
    paths = [root / SAMPLE, root / AUTO / "latest.json"]
    base = root / AUTO
    if base.exists():
        for directory in base.iterdir():
            if not directory.is_dir():
                continue
            try:
                safe = _safe_directory(root, directory.name)
            except ValueError:
                continue
            paths.extend(safe / name for name in ["manifest.json", "passages.jsonl", *METHOD_FILES.values()])
    digest = hashlib.sha256()
    for path in sorted(paths, key=str):
        digest.update(str(path.relative_to(root.resolve()) if path.is_absolute() and root.is_absolute() else path).encode())
        if path.exists():
            digest.update(path.read_bytes())
        else:
            digest.update(b"<missing>")
    return digest.hexdigest()


def load_run(root: Path = ROOT, run_id: str | None = None) -> dict:
    """Load only current-source-valid result envelopes; never repair stale runs."""
    root = Path(root)
    warnings = []
    empty = {"manifest": {}, "results": {method: {} for method in METHOD_FILES}, "warnings": warnings, "run_id": run_id}
    if run_id is None:
        try:
            run_id = _read_json(root / AUTO / "latest.json")["run_id"]
        except (OSError, ValueError, TypeError, KeyError):
            warnings.append("No readable latest automatic run is available.")
            return empty
    directory = _safe_directory(root, run_id)
    empty["run_id"] = run_id
    try:
        manifest = _read_json(directory / "manifest.json")
        if not isinstance(manifest, dict):
            raise ValueError("Manifest is not an object")
        empty["manifest"] = manifest
    except (OSError, ValueError, TypeError) as error:
        warnings.append(f"Run manifest unavailable: {error}")
        return empty
    try:
        passages = {p["passage_id"]: p for p in
                    (json.loads(line) for line in (root / SAMPLE).read_text(encoding="utf-8-sig").splitlines() if line.strip())}
    except (OSError, ValueError, TypeError, KeyError) as error:
        warnings.append(f"Current sample unavailable: {error}")
        return empty
    expected_sample = manifest.get("contract", {}).get("sample_sha256")
    if expected_sample:
        # Text hashes alone miss changes in context, voice and field metadata
        # supplied to extraction. Preserve the selected run's order/subset.
        try:
            snapshot = [json.loads(line) for line in (directory / "passages.jsonl").read_text(
                encoding="utf-8-sig").splitlines() if line.strip()]
            selected_ids = [p["passage_id"] for p in snapshot]
            if len(set(selected_ids)) != len(selected_ids):
                raise ValueError("Saved sample has duplicate passage IDs")
            current_selected = [passages[pid] for pid in selected_ids]

            def sample_hash(items):
                return hashlib.sha256(json.dumps(items, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

            if sample_hash(snapshot) != expected_sample:
                raise ValueError("Saved sample snapshot differs from its recorded contract")
            if sample_hash(current_selected) != expected_sample:
                raise ValueError("Current selected sample context or metadata differs from the recorded extraction input")
        except (OSError, ValueError, TypeError, KeyError) as error:
            warnings.append(f"Run results not applied: sample input is stale or unverifiable ({error})")
            return empty
    for method, filename in METHOD_FILES.items():
        path = directory / filename
        if not path.exists():
            warnings.append(f"{method}: no saved result file yet.")
            continue
        duplicate_ids = set()
        for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            try:
                result = json.loads(line)
                if not isinstance(result, dict):
                    raise ValueError("Result is not an object")
                pid = result.get("passage_id")
                if pid not in passages:
                    raise ValueError("Passage is not in the current sample")
                errors = validate_extraction(result, passages[pid])
                if errors:
                    raise ValueError("; ".join(errors[:3]))
                if pid in empty["results"][method] or pid in duplicate_ids:
                    # A concurrent or malformed run cannot choose a winner by file order.
                    empty["results"][method].pop(pid, None)
                    duplicate_ids.add(pid)
                    raise ValueError("Duplicate passage result; ambiguous entry removed")
                empty["results"][method][pid] = result
            except (ValueError, TypeError, KeyError) as error:
                warnings.append(f"{method} line {line_number}: result not applied ({error})")
    return empty


def flatten(results: dict, passages: dict | list) -> pd.DataFrame:
    """One row per generated proposition; no legacy or assistant labels used."""
    if isinstance(passages, list):
        passages = {p["passage_id"]: p for p in passages}
    rows = []
    for method, records in results.items():
        for pid, result in records.items():
            if result.get("status") not in {"completed", "partial"} or pid not in passages:
                continue
            passage = passages[pid]
            if validate_extraction(result, passage):
                continue
            is_account = passage.get("source_kind") == "listening_account"
            source_unit = (("account:" + str(passage.get("source_record_key") or passage["document_id"])) if is_account else
                           "document:" + passage["document_id"])
            page = passage.get("source_page")
            try:
                viewer_page = int(page) + 1 if page is not None else None
            except (ValueError, TypeError):
                viewer_page = None
            for prop in result["propositions"]:
                rows.append(dict(prop, method=method, extraction_method=result["method"], passage_id=pid,
                                 source_unit=source_unit, source_kind=passage.get("source_kind", "unknown"),
                                 document_id=passage["document_id"], source_voice=passage.get("source_voice", "unknown"),
                                 source_pdf=passage.get("source_pdf"), viewer_page=viewer_page,
                                 source_field=passage.get("source_field"),
                                 source_record_keys=passage.get("source_record_keys") or [passage.get("source_record_key", "")],
                                 source_identity_status=passage.get("metadata", {}).get("source_identity_status", "unknown"),
                                 result_status=result["status"], source_text_sha256=result["source_text_sha256"]))
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=ROW_COLUMNS)


def cluster_propositions(frame: pd.DataFrame, max_clusters: int = 8) -> dict:
    """Deterministic TF-IDF/KMeans groups of generated English propositions.

    Untranslated propositions remain at cluster -1. The representative label is
    a verbatim member reading plus its statement status. Group geometry cannot
    establish agreement, conflict, causal mechanisms or population prevalence.
    """
    if not isinstance(max_clusters, int) or isinstance(max_clusters, bool) or max_clusters < 1:
        raise ValueError("max_clusters must be a positive integer")
    rows = frame.copy().reset_index(drop=True)
    rows["cluster"] = -1
    metadata = {"method": "tfidf_kmeans", "seed": 20261110, "input": "generated_english_propositions_only",
                "meaning": "Geometric candidate groups; not stakeholder agreement or measured conflict",
                "untranslated_or_empty": len(rows), "clusters": 0}
    empty = {"rows": rows, "groups": pd.DataFrame(columns=GROUP_COLUMNS), "metadata": metadata}
    if rows.empty:
        return empty

    def english(row):
        values = [row.get(field) for field in ["reading_en", "subject_en", "relation_en", "object_en"]]
        return " ".join(value.strip() for value in values if isinstance(value, str) and value.strip())

    content = rows.apply(english, axis=1)
    valid = content.str.contains(r"\w", regex=True)
    # A bounded converter can preserve Spanish arguments while supplying only
    # an English predicate. Its readability placeholders are not perspectives.
    incomplete_converter = rows.get("extraction_method", pd.Series("", index=rows.index)).eq("hyperbase_domain_rules_v1") & content.str.contains(
        r"untranslated or unspecified|argument retained in Spanish", case=False, regex=True)
    # The LLM envelope can preserve a grounded quote while abstaining on every
    # English argument. Its fallback display text is not substantive content.
    null_arguments = rows.apply(lambda row: not any(
        isinstance(row.get(field), str) and row.get(field).strip()
        for field in ["subject_en", "relation_en", "object_en"]), axis=1)
    unspecified_only = content.str.replace(r"\[unspecified\]", "", case=False, regex=True).str.replace(
        r"[\s—–\-.,;:]+", "", regex=True).eq("")
    incomplete_llm = null_arguments & unspecified_only
    valid &= ~(incomplete_converter | incomplete_llm)
    metadata["incomplete_converter_readings"] = int(incomplete_converter.sum())
    metadata["unspecified_only_readings"] = int(incomplete_llm.sum())
    metadata["untranslated_or_empty"] = int((~valid).sum())
    if not valid.any():
        return empty
    indexes = rows.index[valid].tolist()
    texts = [content.loc[i] + " " + str(rows.loc[i].get("role", "")) + " " +
             str(rows.loc[i].get("event_status", "")) for i in indexes]
    from sklearn.cluster import KMeans
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2),
                                 token_pattern=r"(?u)\b\w+\b", max_features=12000)
    vectors = vectorizer.fit_transform(texts)
    unique_count = len(set(texts))
    k = min(max_clusters, unique_count, max(1, math.ceil(math.sqrt(len(texts)))))
    if k == 1:
        labels = np.zeros(len(texts), dtype=int)
    else:
        labels = KMeans(n_clusters=k, random_state=20261110, n_init=10).fit_predict(vectors)
    groups = []
    # Canonical IDs are assigned by representative text, not arbitrary KMeans labels.
    members = []
    for label in sorted(set(labels)):
        positions = np.flatnonzero(labels == label)
        centre = np.asarray(vectors[positions].mean(axis=0)).ravel()
        similarity = np.asarray(vectors[positions] @ centre).ravel()
        best = int(positions[int(np.argmax(similarity))])
        representative = rows.loc[indexes[best]]
        reading = representative.get("reading_en") or content.loc[indexes[best]]
        extractive = str(reading) + " [" + str(representative.get("event_status", "unknown")) + "]"
        members.append((extractive, positions))
    for cluster, (label, positions) in enumerate(sorted(members, key=lambda item: item[0])):
        original = [indexes[int(pos)] for pos in positions]
        rows.loc[original, "cluster"] = cluster
        subset = rows.loc[original]
        groups.append({"cluster": cluster, "label": label, "propositions": len(subset),
                       "passages": subset.passage_id.nunique(), "sources": subset.source_unit.nunique()})
    metadata.update(clusters=len(groups), vectorizer="TF-IDF word unigrams/bigrams", features=len(vectorizer.vocabulary_),
                    label_method="representative_member_reading_and_status")
    return {"rows": rows, "groups": pd.DataFrame(groups, columns=GROUP_COLUMNS), "metadata": metadata}
