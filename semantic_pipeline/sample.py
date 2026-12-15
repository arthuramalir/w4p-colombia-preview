"""Build a deterministic, diverse review sample without manufacturing gold labels."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .identity import SourceIndex, stable_id
from .schema import draft_claim, fold

PILOT_IDS = (
    "batch_03_p00-11:11", "batch_03_p00-11:67", "batch_03_p00-11:69",
    "batch_03_p24-35:75", "batch_03_p24-35:85", "batch_07:12",
    "batch_02:29", "batch_03_p12-23:21",
)

# Purposive examples for testing the action/proposal boundary. These are reports
# of training, not verified delivery, participation effects, or labelled gold.
REPORTED_TRAINING_IDS = ("batch_03_p00-11:39", "batch_03_p24-35:94")
LISTENING_WORKSHOP_CHALLENGE_IDS = ("batch_03_p00-11:1",)

# Human-readable translations supplied during the initial desk exercise. These
# are keyed by immutable passage identity, never row order, and remain drafts.
LISTENING_GLOSSES = {
    "passage_3f158856cb5e90de2e4808b53bfb7ccc12b9439b469b7731212106ee9aa56389": "Resources, a portfolio of services, digital marketing. Digital marketing, finance. Charging for services.",
    "passage_652d10c6dc99346bf535e4415420e0de16415b7838e1b4462cc22e7ff09aaa1b": "Lacks solid tools to strengthen and make use of a network map that would expand opportunities to interact with potential customers and present the initiative. Has not significantly increased production because of limited financial resources and difficulties selling products at prices that would increase income.",
    "passage_16707eb5ee0101dfd6e2945a7024de278028e2193b18dfd24dad0efdcee6e4ee": "Cannot provide services in other municipalities, although there is demand. Customer service, accounting, logistics, finance, marketing and sales. Not having money for the project.",
    "passage_1a52a3b57ecf02c5db5a5b68a21a46f413ce725596870c12d39e30638202ca20": "The large investment in advertising; improving brand positioning. Strategic planning, leadership, international tourist destinations, customer service, community processes, SEO positioning, costing tourism experiences, applying for and attracting international resources. Limited resources when starting the project; frequent copying of the brand.",
    "passage_bf5acc1289a0ca28dccac65098e7b03dc6c13f9e861f63bdf1a193a58340a8f5": "Volume and commercialisation. Production facility. Marketing, production and administration. Expanding production and sales.",
    "passage_22d814eacd5f36b7a26af5402d598c1e538c2f617efd347d2de70fd25ebb0b6b": "None. Collective organisation, finance. Collective organisation.",
    "passage_405d52edc30ed77a42e08a5b902eebd5a403bc47505ba582ea1115ce2b615b04": "Low tourist numbers due to migration-related problems and the municipality's poor image. Tourist guiding, a business plan. Becoming known among tourists and the hotel sector.",
    "passage_77b3e7584ac362e539445debf73fb3b5f002b756efe9b6264ce3e0047ea73846": "Difficulties include commercialisation because of the lack of an external warehouse, selling products at a fair price, limited working capital, connectivity for using new technologies in production processes, lack of municipal support described as centralisation and favouritism, and poor road access.",
    "passage_4ad997de13646d61323c6f3141a4a2ddcd97621e5c1962c47b5aff2bdee3fabe": "Formalisation procedures tend to be complex, with requirements that are difficult to understand. Without support, an entrepreneur may give up. Still lacks a formal, up-to-date network map to expand commercialisation activities.",
    "passage_230693b9990d447f7bd3b3e83fbba12f05c3e522a867d63d757140abbc35b84b": "Product prices fall sharply when production is high. Technical advice for crops. Technical advice, production processes, costs, sales. There was no money for planting and maintenance during the work.",
    "passage_2aa3fc55d47887a42296baf98902d7f7eb02cf00372357609e63eaaec48e0f08": "Trademark registration, logo design and registering an exclusive garment.",
    "passage_1df638c1d9e3c01762f366f33e78495ffcee24911527fcbbf6ae8667f3da503e": "They are interested and willing to participate in certification processes and acquire technical tools to improve crop quality for an export product. A main objective is to actively involve young people from the families in every stage of the production chain. They seek technical tools to improve crop health, pest control and soil preparation, and to expand and diversify commercialisation.",
    "passage_dcb9fb237d23cbb11ea33d9d78e5ca338710e5a3ec044965995d0a2e3c1b78ba": "Use the good commercial location to improve the building and the business's appearance.",
    "passage_38c90f6498418e2c8977e8a970b64b9a3121eff24583158774f5db75858957e2": "A means of transport to sell directly.",
    "passage_a328db6c1786a6673e845cbe95df3cd864b0fa6e9a6f46eb9c8ce3c2ff789fa3": "Financial support, training and ongoing support.",
    "passage_abf59894729d6c7c0301772778af33de0784125a1f9055a00b2ae89bd29a9c11": "Financial strengthening and training.",
    "passage_4dfc4eb45888c140e770e016285ae55fe2eb981ffe08c83e160e48dc409cb8b1": "Financial resources and training.",
    "passage_cec0fcae57523f2c3709fe5c2ee374f81a8aa741cb1e34e5db425f11157a8b07": "Financial support to improve stands and adapt sales points, including purchasing raw materials.",
    "passage_c121bb383c5ac85d80f7d369c2df9de0e24a1de1fb67d676ddbdab88923cbb9a": "Financial support and ongoing support.",
    "passage_d257784ab6b7a3cacd7b7f26bd7867921e03b9e0b5aeb6a357726b328ca08067": "Promoting the product.",
}


def _csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _names(value) -> list[str]:
    data = (value or {}).get("data", []) if isinstance(value, dict) else []
    if isinstance(data, dict):
        data = [data]
    return [row.get("attributes", {}).get("name", "") for row in data if isinstance(row, dict)]


def _document_passages(root: Path, index: SourceIndex) -> list[dict]:
    legacy_rows = {}
    for row in _csv(root / "analysis/semantic_evidence.csv"):
        legacy_rows.setdefault(row["claim_id"], row)
    lookup = {row["claim_id"]: row for row in _csv(root / "analysis/embeddings/claims_index.csv")}
    result = []
    for legacy_id, row in sorted(legacy_rows.items()):
        page = int(row["source_page"])
        resolved = index.resolve(row["source_sentence"], page, row["source_batch"])
        if resolved["status"] == "resolved":
            source = resolved
        else:
            # Retain difficult examples, explicitly tagged as ambiguous. Never
            # reassign an ambiguous quote to a different source by first match.
            candidates = resolved.get("candidates", [])
            source = next((c for c in candidates if c["source_pdf"] == row["source_pdf"]), None)
            if source is None:
                continue
        pdf = source["source_pdf"]
        text = index.pages[(Path(pdf).stem, page)]
        start, end = source["start"], source["end"]
        passage_id = resolved.get("passage_id") or stable_id(
            "provisional_passage", source["document_id"], page,
            re.sub(r"\s+", " ", row["source_sentence"]).strip())
        indexed = lookup.get(legacy_id, {})
        attachment_links = index.documents[source["document_id"]]["attachments"]
        record_keys = sorted({f"{a['endpoint']}:{a['record_id']}" for a in attachment_links})
        legacy_key = f"{row['source_endpoint']}:{row['source_record_id']}"
        record_key = legacy_key if legacy_key in record_keys else (record_keys[0] if len(record_keys) == 1 else None)
        reasons = []
        if legacy_id in PILOT_IDS:
            reasons.append("eight_passage_pilot")
        if resolved["status"] != "resolved":
            reasons.append("source_ambiguity")
        if row.get("modality") in {"negated", "conditional", "hypothetical"} or re.search(r"\b(no|sin|nunca)\b", fold(row["source_sentence"])):
            reasons.append("negation_or_condition")
        if re.match(r"(?i)\s*(esto|estos|esta|ellas|ellos|lo anterior)\b", row["source_sentence"]):
            reasons.append("context_dependent_reference")
        if row.get("claim_type") in {"reported_outcome", "measured_outcome", "proposed_action"}:
            reasons.append(row["claim_type"])
        if re.search(r"formaci|capacit|taller|asistencia t[eé]cnica", row["source_sentence"], re.I):
            reasons.append("training_query_candidate")
        result.append({
            "passage_id": passage_id, "document_id": source["document_id"],
            "source_kind": "document", "source_voice": "report_summary",
            "source_record_key": record_key, "source_record_keys": record_keys,
            "source_pdf": pdf, "source_page": page, "source_field": "pdf_text",
            "text_es": text[start:end], "context_es": text[max(0, start - 240):min(len(text), end + 240)],
            "source_text": text,
            "span": {"start": start, "end": end, "basis": "raw_pdf_page_text"},
            "gloss_en": row.get("gloss_en") or None,
            "legacy_claim_ids": [legacy_id], "selection_reasons": reasons,
            "metadata": {
                "legacy": {key: row.get(key, "") for key in
                           ("claim_type", "modality", "polarity", "subject_text", "operator_text", "object_text", "themes")},
                "legacy_readings": [{key: row.get(key, "") for key in
                                    ("claim_id", "claim_type", "modality", "polarity", "subject_text", "operator_text", "object_text", "themes")}],
                "legacy_issue": indexed.get("issue"),
                "territories": [v for v in indexed.get("zone", "").split(";") if v],
                "quote_match": source["match_kind"],
                "source_identity_status": resolved["status"],
                "source_candidates": resolved.get("candidates", []),
                "source_attachment_ids": sorted({a["attachment_id"] for a in attachment_links}),
                "source_record_name": row.get("source_record_name"),
                "legacy_annotation_status": "unreviewed",
                "gloss_en_method": "existing_assistant_gloss_unreviewed" if row.get("gloss_en") else "unavailable",
                "context_span_start": max(0, start - 240),
            },
        })
    # One span can have multiple old claim readings. Preserve them without
    # sampling the same passage twice or implying independent confirmation.
    unique = {}
    for passage in result:
        key = passage["passage_id"]
        if key in unique:
            unique[key]["legacy_claim_ids"].extend(passage["legacy_claim_ids"])
            unique[key]["metadata"]["legacy_readings"].extend(passage["metadata"]["legacy_readings"])
            unique[key]["selection_reasons"] = sorted(set(unique[key]["selection_reasons"] + passage["selection_reasons"]))
        else:
            unique[key] = passage
    return list(unique.values())


def _listening_passages(root: Path) -> list[dict]:
    # Reuse the current audited cleaning and name redaction. No raw name or
    # unredacted source field is written to the evaluation artifacts.
    from perception_analysis import redact, strip_html, strip_prompts
    path = root / "raw/perceptions.json"
    records = json.loads(path.read_text(encoding="utf-8")).get("data", [])
    result = []
    for row in records:
        attrs = row.get("attributes", {})
        record_id = str(row["id"])
        document_id = stable_id("record", "perceptions", record_id)
        for field in ("retos", "oportunidades"):
            text, had_prompt = strip_prompts(redact(strip_html(attrs.get(field, ""))))
            if not text:
                continue
            version_id = stable_id("version", document_id, field, text)
            passage_id = stable_id("passage", version_id, field, 0, len(text), text)
            result.append({
                "passage_id": passage_id, "document_id": document_id,
                "source_kind": "listening_account", "source_voice": "facilitator_recorded_account",
                "source_record_key": f"perceptions:{record_id}", "source_record_keys": [f"perceptions:{record_id}"],
                "source_pdf": None, "source_page": None, "source_field": field,
                "text_es": text, "context_es": text, "source_text": text,
                "span": {"start": 0, "end": len(text), "basis": "redacted_cleaned_record_field"},
                "gloss_en": None, "legacy_claim_ids": [], "selection_reasons": ["recorded_listening", field],
                "metadata": {
                    "record_version_id": version_id,
                    "question_context": "challenges" if field == "retos" else "opportunities",
                    "source_date": attrs.get("date"), "date_basis": "source_date" if attrs.get("date") else "undated",
                    "territories": _names(attrs.get("zones")),
                    "programme_topics": _names(attrs.get("topics")),
                    "quote_match": "exact_in_redacted_cleaned_field",
                    "source_identity_status": "record_field_identified",
                    "had_prompt_removed": had_prompt,
                    "translation_status": "english_gloss_not_available",
                    "legacy": {},
                },
            })
    return result


def _order(passage: dict) -> str:
    return hashlib.sha256(passage["passage_id"].encode("utf-8")).hexdigest()


def _select_documents(candidates: list[dict], size: int) -> list[dict]:
    selected, seen, per_doc = [], set(), Counter()

    def add(passage, reason):
        if passage["passage_id"] in seen or len(selected) >= size:
            return
        seen.add(passage["passage_id"])
        passage["selection_reasons"] = sorted(set(passage["selection_reasons"] + [reason]))
        selected.append(passage)
        per_doc[passage["document_id"]] += 1

    for legacy_id in PILOT_IDS:
        for passage in candidates:
            if legacy_id in passage["legacy_claim_ids"]:
                add(passage, "pilot_retained")
    for legacy_id in REPORTED_TRAINING_IDS:
        for passage in candidates:
            if legacy_id in passage["legacy_claim_ids"]:
                add(passage, "reported_training_action_positive_draft")
    for legacy_id in LISTENING_WORKSHOP_CHALLENGE_IDS:
        for passage in candidates:
            if legacy_id in passage["legacy_claim_ids"]:
                add(passage, "listening_workshop_negative_challenge")
    strata = [
        ("training_query_candidate", lambda p: "training_query_candidate" in p["selection_reasons"]),
        ("source_ambiguity", lambda p: p["metadata"]["source_identity_status"] != "resolved"),
        ("negation_or_condition", lambda p: "negation_or_condition" in p["selection_reasons"]),
        ("context_dependent_reference", lambda p: "context_dependent_reference" in p["selection_reasons"]),
        *[(kind, lambda p, kind=kind: p["metadata"]["legacy"]["claim_type"] == kind)
          for kind in ("proposed_action", "reported_outcome", "measured_outcome", "causal_claim", "need", "constraint", "capacity")],
    ]
    for reason, predicate in strata:
        ranked = sorted((p for p in candidates if predicate(p) and p["passage_id"] not in seen),
                        key=lambda p: (per_doc[p["document_id"]], _order(p)))
        # Pick two per stratum, favouring document diversity.
        for passage in ranked[:2]:
            add(passage, f"stratum:{reason}")
    while len(selected) < size:
        remaining = [p for p in candidates if p["passage_id"] not in seen]
        if not remaining:
            break
        passage = min(remaining, key=lambda p: (per_doc[p["document_id"]], _order(p)))
        add(passage, "document_diversity")
    return selected


def assign_leakage_groups(passages: list[dict], threshold: float = .8) -> list[dict]:
    """Keep complete source documents and repeated/near-repeated spans together.

    Similarity is token-set Jaccard (>=.8; >=8 tokens). This is an explicit
    conservative leakage heuristic, not a semantic equivalence judgement.
    """
    parent = {p["document_id"]: p["document_id"] for p in passages}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            lo, hi = sorted((a, b))
            parent[hi] = lo

    tokens = [set(re.findall(r"[a-z0-9]+", fold(p["text_es"]))) for p in passages]
    normalized = [" ".join(re.findall(r"[a-z0-9]+", fold(p["text_es"]))) for p in passages]
    for i, first in enumerate(passages):
        for j in range(i):
            if first["document_id"] == passages[j]["document_id"]:
                continue
            same = normalized[i] == normalized[j]
            near = min(len(tokens[i]), len(tokens[j])) >= 8 and len(tokens[i] & tokens[j]) / max(1, len(tokens[i] | tokens[j])) >= threshold
            if same or near:
                union(first["document_id"], passages[j]["document_id"])
            # An unresolved source cannot be allowed to span tuning/test sets.
        for candidate in first.get("metadata", {}).get("source_candidates", []):
            candidate_doc = candidate.get("document_id")
            if candidate_doc in parent:
                union(first["document_id"], candidate_doc)
    members = defaultdict(list)
    for document_id in parent:
        members[find(document_id)].append(document_id)
    groups = {doc: stable_id("group", sorted(members[find(doc)])) for doc in parent}
    # Deterministic split allocation across groups, stratified by source kind.
    source_groups = defaultdict(set)
    for passage in passages:
        source_groups[passage["source_kind"]].add(groups[passage["document_id"]])
    splits = {}
    for kind, kind_groups in sorted(source_groups.items()):
        ordered = sorted(kind_groups, key=lambda group: hashlib.sha256(group.encode()).hexdigest())
        n_test = max(1, round(len(ordered) * .25)) if len(ordered) > 1 else 0
        for i, group in enumerate(ordered):
            splits.setdefault(group, "held_out" if i < n_test else "development")
    for passage in passages:
        passage["leakage_group_id"] = groups[passage["document_id"]]
        passage["split"] = splits[passage["leakage_group_id"]]
    return passages


def build_sample(root: Path, size: int = 80) -> list[dict]:
    """Return source passages; labels from draft_claim remain unreviewed.

    The 75/25 document/account allocation is a deliberate review design, not
    proportional sampling or a representative estimate of community opinion.
    """
    if not 50 <= size <= 100:
        raise ValueError("The bounded review sample must contain 50–100 passages")
    root = Path(root)
    index = SourceIndex(root)
    document_candidates = _document_passages(root, index)
    listening = sorted(_listening_passages(root), key=_order)
    n_listening = min(len(listening), max(10, size // 4))
    selected = _select_documents(document_candidates, size - n_listening)
    # Alternating question fields and avoiding multiple fields from one account
    # in this first sample gives coverage without confusing response units.
    selected_records = set()
    for field in ("retos", "oportunidades"):
        quota = n_listening // 2 if field == "retos" else n_listening - n_listening // 2
        for passage in (p for p in listening if p["source_field"] == field):
            if passage["document_id"] in selected_records:
                continue
            selected.append(passage)
            selected_records.add(passage["document_id"])
            quota -= 1
            if quota <= 0:
                break
    if len(selected) != size:
        raise ValueError(f"Insufficient usable passages: requested {size}, built {len(selected)}")
    for passage in selected:
        if passage["passage_id"] in LISTENING_GLOSSES:
            passage["gloss_en"] = LISTENING_GLOSSES[passage["passage_id"]]
            passage["metadata"]["gloss_en_method"] = "assistant_draft_translation_unreviewed"
            passage["metadata"]["translation_status"] = "assistant_draft_translation_unreviewed"
    return assign_leakage_groups(selected)


def sample_summary(passages: list[dict]) -> dict:
    return {
        "passages": len(passages), "documents_or_accounts": len({p["document_id"] for p in passages}),
        "source_kinds": dict(Counter(p["source_kind"] for p in passages)),
        "splits": dict(Counter(p["split"] for p in passages)),
        "source_identity_status": dict(Counter(p["metadata"]["source_identity_status"] for p in passages)),
        "legacy_claim_types": dict(Counter(p["metadata"].get("legacy", {}).get("claim_type", "unknown") for p in passages)),
        "review_status": "all_unreviewed_draft", "gold_labels": 0,
        "selection_note": "Deliberately mixed review sample; neither population-representative nor an accuracy benchmark until reviewed.",
    }
