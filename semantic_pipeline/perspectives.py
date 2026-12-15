"""Read-only comparison of the saved similarity map and English perspective frames.

The frames are assistant-authored interpretations accepted as working inputs by
the owner. They are not a trained model, an automatic conversion of Hyperbase,
or semantic gold. Source identity and review metadata are preserved separately.
No model loading, downloads, cloud calls, or production writes occur here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    "analysis/semantic_evaluation/passages.jsonl",
    "analysis/semantic_evaluation/claims_draft.jsonl",
    "analysis/semantic_evaluation/evidence_graph.json",
    "analysis/semantic_evaluation/methods/hyperbase_parses.jsonl",
    "semantic_pipeline/data/perspective_readings.json",
    "analysis/embeddings/claims_index.csv",
    "analysis/embeddings/embeddings_local.npy",
    "analysis/embeddings/views/community_assignments.csv",
    "redact_names.json",
)
READING_FIELDS = (
    "summary_en", "subject_en", "relation_en", "object_en", "perspective_en", "perspective_family_en",
    "category", "status", "attribution_en", "conditions_en", "negation_en",
    "time_en", "decision_question_en", "topics", "populations",
)
LIST_FIELDS = {"conditions_en", "negation_en", "topics", "populations"}
NEIGHBOR_COLUMNS = ["passage_id", "summary_en", "cosine", "old_issue", "old_community",
                    "source_kind", "source_unit", "category", "status", "perspective_en", "matched_claim_ids"]
SUMMARY_COLUMNS = ["perspective_en", "passages", "sources", "documents", "accounts"]


def fingerprint(root: Path = ROOT) -> str:
    """Hash content, including missing-file markers, for cache invalidation."""
    digest = hashlib.sha256()
    root = Path(root)
    for rel in INPUTS:
        digest.update(rel.encode("utf-8"))
        path = root / rel
        if path.exists():
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
        else:
            digest.update(b"<missing>")
    return digest.hexdigest()


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def _redact(value):
    from perception_analysis import redact
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    return value


def _source_unit(passage: dict) -> str:
    # The two fields of one Listening account remain one source unit.
    if passage.get("source_kind") == "listening_account":
        return "account:" + str(passage.get("source_record_key") or passage["document_id"])
    return "document:" + passage["document_id"]


def _fallback(passage: dict) -> dict:
    """Keep missing mappings visible without pretending to have run extraction."""
    return {
        "summary_en": passage.get("gloss_en") or "English reading unavailable",
        "subject_en": "Unknown", "relation_en": "Not mapped", "object_en": "Unknown",
        "perspective_en": "Not yet mapped", "perspective_family_en": "Not yet grouped",
        "category": "context", "status": "unknown",
        "attribution_en": ("Institutional report; individual speaker unspecified"
                           if passage.get("source_kind") == "document"
                           else "Facilitator-recorded account; individual speaker unspecified"),
        "conditions_en": [], "negation_en": [], "time_en": "Unspecified",
        "decision_question_en": "What does this account add to the problem understanding?",
        "topics": [], "populations": [],
    }


def _production(root: Path, warnings: list[str]) -> dict:
    result = {"index": pd.DataFrame(), "vectors": np.empty((0, 0)),
              "positions": {}, "communities": {}, "status": "unavailable"}
    index_path, vector_path = root / INPUTS[5], root / INPUTS[6]
    if not index_path.exists() or not vector_path.exists():
        warnings.append("Saved production claim index or vectors are unavailable; cosine comparisons are disabled.")
        return result
    try:
        index = pd.read_csv(index_path, dtype=str).fillna("")
        vectors = np.load(vector_path, allow_pickle=False)
        if ("claim_id" not in index or index.claim_id.duplicated().any() or
                vectors.ndim != 2 or len(vectors) != len(index) or vectors.shape[1] == 0 or
                not np.isfinite(vectors).all()):
            raise ValueError("Saved production vectors and claim IDs are inconsistent")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if np.any(norms <= 0):
            raise ValueError("Saved production vectors include zero vectors")
        result.update(index=index, vectors=vectors / norms,
                      positions={cid: i for i, cid in enumerate(index.claim_id)}, status="available")
        community_path = root / INPUTS[7]
        if community_path.exists():
            communities = pd.read_csv(community_path, dtype={"claim_id": str})
            if communities.claim_id.duplicated().any():
                warnings.append("Duplicate community IDs; community labels are unavailable.")
            else:
                result["communities"] = communities.set_index("claim_id").community.to_dict()
    except (OSError, ValueError, KeyError) as error:
        warnings.append(f"Cosine comparison unavailable: {error}")
        result.update(index=pd.DataFrame(), vectors=np.empty((0, 0)), positions={}, status="invalid")
    return result


def load_comparison(root: Path = ROOT) -> dict:
    """Load source-linked frames and saved vectors; callers may cache by fingerprint.

    Row ``viewer_page`` is 1-based; ``source_page`` preserves the original
    zero-based extraction page. Actor mentions and recorded associations remain
    separate lists. No association supplies an invented speaker/provider.
    """
    root = Path(root)
    warnings = []
    passages = _jsonl(root / INPUTS[0])
    ids = [p["passage_id"] for p in passages]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate passage IDs in comparison sample")
    if not passages:
        warnings.append("Local evaluation passages are unavailable. Run python -m semantic_pipeline build first.")
    drafts = {}
    for draft in _jsonl(root / INPUTS[1]):
        drafts.setdefault(draft["passage_id"], []).append(draft)
    hyperbase = {item["passage_id"]: _redact(item) for item in _jsonl(root / INPUTS[3])}
    annotations, annotation_meta = {}, {}
    annotation_path = root / INPUTS[4]
    if annotation_path.exists():
        annotation_meta = json.loads(annotation_path.read_text(encoding="utf-8-sig"))
        for item in annotation_meta.get("readings", []):
            if item["passage_id"] in annotations:
                raise ValueError("Duplicate perspective reading IDs")
            annotations[item["passage_id"]] = item
    else:
        warnings.append("English perspective mappings are unavailable; source glosses are shown as unmapped context.")
    production = _production(root, warnings)
    by_claim = (production["index"].set_index("claim_id").to_dict("index")
                if not production["index"].empty else {})
    graph_path = root / INPUTS[2]
    graph = json.loads(graph_path.read_text(encoding="utf-8-sig")) if graph_path.exists() else {"nodes": [], "edges": []}
    graph_nodes = {item["id"]: item for item in graph["nodes"]}
    outgoing = {}
    for edge in graph["edges"]:
        outgoing.setdefault(edge["source"], []).append(edge)
    rows = []
    stale = 0
    for passage in passages:
        pid = passage["passage_id"]
        annotation = annotations.get(pid)
        mapping_status = "assistant_authored_working_input" if annotation else "unmapped"
        if annotation and annotation.get("source_text_sha256"):
            actual = hashlib.sha256(passage["text_es"].encode("utf-8")).hexdigest()
            if actual != annotation["source_text_sha256"]:
                annotation, mapping_status = None, "stale_mapping_not_applied"
                stale += 1
        reading = _fallback(passage)
        if annotation:
            reading.update({key: annotation[key] for key in READING_FIELDS if key in annotation})
        for field in LIST_FIELDS:
            if not isinstance(reading[field], list):
                raise ValueError(f"Expected list {field} for {pid}")
        meta = passage.get("metadata", {})
        legacy_ids = list(dict.fromkeys(passage.get("legacy_claim_ids", [])))
        matched_ids = [cid for cid in legacy_ids if cid in production["positions"]]
        issues = list(dict.fromkeys(by_claim[cid].get("issue", "unmapped") for cid in matched_ids))
        communities = list(dict.fromkeys(production["communities"][cid] for cid in matched_ids
                                        if cid in production["communities"]))
        # Record keys are candidate metadata for unresolved documents, never certain actor links.
        record_keys = sorted(set(passage.get("source_record_keys") or [passage.get("source_record_key", "")]) - {""})
        mentions, recorded = [], []
        for edge in outgoing.get(pid, []):
            target = edge["target"]
            if edge["relation"] == "mentions_mapping_actor":
                mentions.append({"actor_id": target, "label": graph_nodes.get(target, {}).get("label", target),
                                 "basis": edge.get("status"), "spans": edge.get("spans", [])})
            elif (edge["relation"] == "source_record" and
                  meta.get("source_identity_status") in {"resolved", "record_field_identified"}):
                for association in outgoing.get(target, []):
                    if association["relation"] == "recorded_actor_association":
                        aid = association["target"]
                        item = {"actor_id": aid, "label": graph_nodes.get(aid, {}).get("label", aid),
                                "role": association.get("role", "unspecified"), "record_key": target}
                        if item not in recorded:
                            recorded.append(item)
        raw_page = passage.get("source_page")
        try:
            viewer_page = int(raw_page) + 1 if raw_page is not None else None
        except (ValueError, TypeError):
            viewer_page = None
        old_issue = ", ".join(issues) or meta.get("legacy_issue") or "Not in production claim map"
        baseline_status = ("Saved production vectors matched by legacy claim ID" if matched_ids else
                           "Listening account: not embedded in production claim map" if passage.get("source_kind") == "listening_account" else
                           "No matched saved production vector")
        row = dict(reading, passage_id=pid, document_id=passage["document_id"],
                   source_unit=_source_unit(passage), source_kind=passage.get("source_kind", "unknown"),
                   source_voice=passage.get("source_voice", "unknown"), source_pdf=passage.get("source_pdf"),
                   source_page=raw_page, viewer_page=viewer_page, source_field=passage.get("source_field"),
                   source_record_keys=record_keys, identity_status=meta.get("source_identity_status", "unknown"),
                   quote_match=meta.get("quote_match", "unknown"), split=passage.get("split", "unknown"),
                   old_issue=old_issue, old_community=", ".join(str(c) for c in communities) or "Unavailable",
                   old_claim_ids=matched_ids, legacy_claim_ids=legacy_ids, has_old_vector=bool(matched_ids),
                   baseline_status=baseline_status, territories=meta.get("territories", []),
                   sectors=sorted({v for draft in drafts.get(pid, []) for v in draft.get("facets", {}).get("sectors", [])}),
                   mentions=mentions, recorded_actors=recorded, has_hyperbase=pid in hyperbase,
                   mapping_status=mapping_status, working_acceptance="Owner accepted for prototype; not independent semantic gold",
                   text_es=passage["text_es"], gloss_en=passage.get("gloss_en"), context_es=passage.get("context_es", ""))
        rows.append(_redact(row))
    if stale:
        warnings.append(f"{stale} perspective mappings no longer match source text and were not applied.")
    frame = pd.DataFrame(rows)
    # Stable empty schema lets the UI filter without a KeyError on absent local artifacts.
    if frame.empty:
        frame = pd.DataFrame(columns=list(READING_FIELDS) + ["passage_id", "document_id", "source_unit", "source_kind",
                              "source_voice", "source_pdf", "source_page", "viewer_page", "source_field", "source_record_keys",
                              "identity_status", "quote_match", "split", "old_issue", "old_community", "old_claim_ids",
                              "legacy_claim_ids", "has_old_vector", "baseline_status", "territories", "sectors", "mentions",
                              "recorded_actors", "has_hyperbase", "mapping_status", "working_acceptance", "text_es", "gloss_en", "context_es"])
    from perception_analysis import ISSUE_LABELS
    frame["old_issue"] = frame.old_issue.map(lambda value: ", ".join(ISSUE_LABELS.get(x.strip(), x.strip()) for x in str(value).split(",")))
    metadata = {
        "fingerprint": fingerprint(root), "passages": len(frame),
        "sources": frame.source_unit.nunique(),
        "documents": frame.loc[frame.source_kind.eq("document"), "source_unit"].nunique(),
        "accounts": frame.loc[frame.source_kind.eq("listening_account"), "source_unit"].nunique(),
        "annotations": int(frame.mapping_status.eq("assistant_authored_working_input").sum()),
        "old_vector_coverage": int(frame.has_old_vector.sum()), "hyperbase_passages": int(frame.has_hyperbase.sum()),
        "production_claims": len(production["index"]), "production_vector_status": production["status"],
        "annotation_version": annotation_meta.get("version", "unavailable"),
        "annotation_method": annotation_meta.get("method", "unavailable"),
        "comparison_scope": "Same sampled passages where legacy claim IDs match saved production vectors",
        "new_model_status": "Assistant-authored perspective frames; no new encoder trained; no automatic Hyperbase conversion",
    }
    return {"rows": frame, "passages": {p["passage_id"]: _redact(p) for p in passages},
            "drafts": _redact(drafts), "hyperbase": hyperbase, "production": production,
            "metadata": metadata, "warnings": warnings}


def cosine_neighbors(data: dict, passage_id: str, limit: int = 8,
                     candidate_ids: list[str] | None = None) -> pd.DataFrame:
    """Rank saved-vector-covered sample passages, excluding the selected passage.

    Multiple legacy claims use the unit-normalized mean of their saved unit
    vectors. This is an aggregate passage representation, explicitly not a
    new embedding run. Uncovered accounts never receive fabricated scores.
    """
    if limit < 1:
        return pd.DataFrame(columns=NEIGHBOR_COLUMNS)
    rows, production = data["rows"], data["production"]
    positions, vectors = production["positions"], production["vectors"]
    selected = rows[rows.passage_id.eq(passage_id)]
    if selected.empty or not bool(selected.iloc[0].has_old_vector):
        return pd.DataFrame(columns=NEIGHBOR_COLUMNS)

    def representation(row):
        array = vectors[[positions[cid] for cid in row.old_claim_ids]]
        mean = array.mean(axis=0)
        norm = np.linalg.norm(mean)
        return mean / norm if norm > 0 else None

    selected_vector = representation(selected.iloc[0])
    if selected_vector is None:
        return pd.DataFrame(columns=NEIGHBOR_COLUMNS)
    candidates = rows[rows.has_old_vector.eq(True) & rows.passage_id.ne(passage_id)]
    if candidate_ids is not None:
        candidates = candidates[candidates.passage_id.isin(candidate_ids)]
    results = []
    for row in candidates.itertuples():
        vector = representation(row)
        if vector is None:
            continue
        result = {key: getattr(row, key) for key in NEIGHBOR_COLUMNS if key not in {"cosine", "matched_claim_ids"}}
        result.update(cosine=float(np.clip(selected_vector @ vector, -1., 1.)), matched_claim_ids=row.old_claim_ids)
        results.append(result)
    if not results:
        return pd.DataFrame(columns=NEIGHBOR_COLUMNS)
    return (pd.DataFrame(results, columns=NEIGHBOR_COLUMNS)
            .sort_values(["cosine", "passage_id"], ascending=[False, True]).head(limit).reset_index(drop=True))


def perspective_summary(rows: pd.DataFrame, group: str = "perspective_en") -> pd.DataFrame:
    """Describe source coverage, never prevalence or independent confirmations."""
    columns = [group, "passages", "sources", "documents", "accounts"]
    if rows.empty:
        return pd.DataFrame(columns=columns)
    results = []
    for value, subset in rows.groupby(group, dropna=False, sort=True):
        results.append({group: value, "passages": len(subset), "sources": subset.source_unit.nunique(),
                        "documents": subset.loc[subset.source_kind.eq("document"), "source_unit"].nunique(),
                        "accounts": subset.loc[subset.source_kind.eq("listening_account"), "source_unit"].nunique()})
    return pd.DataFrame(results, columns=columns).sort_values(["sources", "passages", group], ascending=[False, False, True]).reset_index(drop=True)


def export_comparison(data: dict, rows: pd.DataFrame | None = None) -> str:
    """Export local English frames plus evidence identity; omit production arrays."""
    rows = data["rows"] if rows is None else rows
    return json.dumps({"schema_version": "1.0", "metadata": data["metadata"],
                       "working_acceptance": "Accepted for prototype development; original review flags preserved",
                       "rows": json.loads(rows.to_json(orient="records", force_ascii=False))}, ensure_ascii=False, indent=2)
