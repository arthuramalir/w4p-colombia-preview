"""Shared contract for automatic extraction routes, independent of manual labels.

Validation checks structure and evidence identity, not whether an interpretation
is semantically correct. Offsets use Python Unicode characters in ``text_es``;
they are neither UTF-16 offsets nor offsets in a normalised or translated copy.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

SCHEMA_VERSION = "1.0"
SCHEMA_PATH = Path(__file__).with_name("proposition.schema.json")


def source_hash(passage: dict) -> str:
    """Hash the exact supplied source text, preserving whitespace and accents."""
    return hashlib.sha256(passage["text_es"].encode("utf-8")).hexdigest()


def make_result(passage: dict, method: str, status: str = "completed") -> dict:
    """Create an empty result envelope without copying legacy interpretations."""
    return {
        "schema_version": SCHEMA_VERSION,
        "passage_id": passage["passage_id"],
        "source_text_sha256": source_hash(passage),
        "method": method,
        "status": status,
        "propositions": [],
        "errors": [],
        "metadata": {
            "source_voice": passage.get("source_voice", "unknown"),
            "offset_basis": "python_unicode_characters_in_text_es",
            "semantic_review": "unreviewed_draft",
        },
    }


@lru_cache(maxsize=1)
def _validator():
    import jsonschema
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema)


def validate_extraction(result: dict, passage: dict) -> list[str]:
    """Return structural, provenance and exact-source-span errors.

    Malformed model responses return errors instead of raising during secondary
    evidence checks. Empty extractions are valid: a method can abstain without
    fabricating a proposition. A partial Spanish converter result may leave
    English fields null and retain the original Spanish fragments explicitly.
    """
    errors = [
        f"{'.'.join(map(str, e.absolute_path)) or '$'}: {e.message}"
        for e in sorted(_validator().iter_errors(result), key=lambda e: str(e.absolute_path))
    ]
    if not isinstance(result, dict):
        return errors
    if result.get("passage_id") != passage.get("passage_id"):
        errors.append("passage_id: does not match the supplied passage")
    if result.get("source_text_sha256") != source_hash(passage):
        errors.append("source_text_sha256: source text changed or belongs to another passage")
    propositions = result.get("propositions")
    if not isinstance(propositions, list):
        return errors
    text = passage["text_es"]
    identifiers = set()
    for index, proposition in enumerate(propositions):
        if not isinstance(proposition, dict):
            continue
        identifier = proposition.get("id")
        if isinstance(identifier, str):
            if identifier in identifiers:
                errors.append(f"propositions.{index}.id: duplicate proposition ID")
            identifiers.add(identifier)
        evidence = proposition.get("evidence")
        if not isinstance(evidence, list):
            continue
        for span_index, span in enumerate(evidence):
            if not isinstance(span, dict):
                continue
            start, end = span.get("start"), span.get("end")
            valid = (type(start) is int and type(end) is int and
                     0 <= start < end <= len(text) and text[start:end] == span.get("text"))
            if not valid:
                errors.append(f"propositions.{index}.evidence.{span_index}: text does not match its exact source span")
    return errors
