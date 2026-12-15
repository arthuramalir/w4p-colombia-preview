"""Reviewable claim frames for Listening material; lexical output is never gold.

The deliberately small baseline finds evidence cues, rather than interpreting
unmentioned people, successful delivery, causality, or participant positions.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .identity import stable_id

SCHEMA_VERSION = "1.0"
SCHEMA_PATH = Path(__file__).with_name("claim.schema.json")


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


# Each label is a candidate supported by an explicit lexical cue. Facets are
# independent: mentioning women is population evidence, not a gender barrier.
CUES = {
    "sectors": {
        "agriculture": ["agricultur", "agropecuari", "ganader", "cultivo", "cosecha", "leche", "productores"],
        "tourism": ["turismo", "turistic", "gastronom", "hotel", "hospedaje"],
        "commerce": ["comercializ", "venta", "compradores", "mercado"],
    },
    "populations": {
        "women": ["mujer", "madres"], "youth": ["joven", "juventud", "adolescent"],
        "rural_producers": ["campesin", "productores", "productoras"],
    },
    "barriers": {
        "care_responsibilities": ["cuidad", "cuidado", "domestic", "hijos", "crianza"],
        "transport_access": ["transporte", "movilidad", "desplazamiento", "vias"],
        "finance_access": ["credito", "garantias", "financiamiento", "financiacion", "capital"],
        "market_access": ["compradores", "comercializacion", "mercado", "precio de venta"],
        "schedule_constraints": ["horarios", "tiempos y plazos", "tiempo disponible", "ciclo de cosecha"],
        "connectivity": ["conectividad", "internet"],
    },
    "activities": {
        "training": ["formacion", "capacit", "taller", "asistencia tecnica", "educacion"],
        "participation": ["participacion", "participar", "asistencia"],
        "care_services": ["servicios de cuidado", "cuidado infantil", "guarderia", "cuidadoras"],
        "collective_purchasing": ["compra colectiva", "compras colectivas"],
    },
    "outcomes": {
        "employment": ["empleo", "trabajo remunerado", "insercion laboral"],
        "income": ["ingreso", "rentabilidad", "precio de venta"],
        "participation": ["participacion", "asistencia"],
    },
    "resources": {
        "credit": ["credito", "fondo rotatorio"], "transport": ["motocarguero", "vehiculo", "transporte"],
        "care": ["cuidado infantil", "servicios de cuidado", "cuidadoras"],
        "knowledge": ["conocimiento", "capacidades tecnicas", "formacion", "capacitacion"],
    },
    "territories": {"Necocli": ["necocli"], "Cartagena": ["cartagena"], "Bogota": ["bogota"]},
}


def _matches(text: str, terms: list[str]):
    # Map folded characters to original offsets, including decomposed Unicode.
    # This keeps the cue grounded even if removing accents changes text length.
    normalized_chars, positions = [], []
    for original_index, char in enumerate(text):
        for normalized_char in fold(char):
            normalized_chars.append(normalized_char)
            positions.append(original_index)
    normalized = "".join(normalized_chars)
    for term in terms:
        pattern = rf"(?<![a-z]){re.escape(term)}[a-z]*(?![a-z])"
        for match in re.finditer(pattern, normalized):
            yield positions[match.start()], positions[match.end() - 1] + 1


def draft_claim(passage: dict) -> dict:
    """A transparent deterministic baseline, with cue spans and abstentions.

    Legacy semantic labels are copied as legacy annotations, not validated gold.
    Event statuses derived from those labels are explicitly draft interpretations.
    """
    text = passage["text_es"]
    legacy = passage.get("metadata", {}).get("legacy", {})
    claim_type = legacy.get("claim_type") or "unknown"
    modality = legacy.get("modality") or "unknown"
    event_status = {
        "need": "reported_state", "capacity": "reported_state", "constraint": "reported_state",
        "proposed_action": "proposed", "expected_outcome": "expected_outcome",
        "reported_outcome": "reported_outcome", "measured_outcome": "measured_outcome",
        "causal_claim": "reported_state",
    }.get(claim_type, "unknown")
    facets = {key: [] for key in CUES}
    cues = []
    folded = fold(text)
    # An explicit barrier context is needed before a resource mention is labelled
    # a candidate barrier; these are still draft cues, never asserted mechanisms.
    barrier_context = bool(re.search(r"\b(no|sin|falta|dificult\w*|limit\w*|barrer\w*|impid\w*|imped\w*|obstacul\w*|restric\w*|carga\w*)\b", folded))
    for facet, labels in CUES.items():
        for label, terms in labels.items():
            matches = sorted(set(_matches(text, terms)))
            if not matches or (facet == "barriers" and not barrier_context):
                continue
            facets[facet].append(label)
            for start, end in matches:
                cues.append({"facet": facet, "label": label, "text": text[start:end], "start": start, "end": end})
    # The source record supplies territory context separately from text cues.
    for territory in passage.get("metadata", {}).get("territories", []):
        if territory and territory not in facets["territories"]:
            facets["territories"].append(territory)
    notes = ["All classifications are unreviewed draft labels; lexical overlap does not establish a relationship."]
    if passage["source_kind"] == "document":
        notes.append("Working assumption authorised by the project owner: institutional report content is accepted as correct for current analysis. Review flags are retained for later; this does not validate automatic coding or resolve source identity.")
    if claim_type != "unknown":
        notes.append("Claim type, modality and proposition fragments are copied from unreviewed legacy extraction.")
    if passage["source_kind"] == "listening_account":
        notes.append("Facilitator-recorded account: the grammatical subject is not automatically the speaker.")
    negation_cues = [m.group(0) for m in re.finditer(r"\b(?:no|nunca|sin|tampoco)\b", folded)]
    return {
        "schema_version": SCHEMA_VERSION,
        "claim_id": stable_id("claim", passage["passage_id"], "lexical_draft_v1"),
        "passage_id": passage["passage_id"], "document_id": passage["document_id"],
        "text_es": text, "gloss_en": passage.get("gloss_en"),
        "attribution": {
            "source_voice": passage["source_voice"], "speaker_text": None, "reporter_text": None,
            "about_text": legacy.get("subject_text") or None,
        },
        "proposition": {
            "claim_type": claim_type,
            "subject_text": legacy.get("subject_text") or None,
            "operator_text": legacy.get("operator_text") or None,
            "object_text": legacy.get("object_text") or None,
            "target_text": None, "modality": modality,
            "negated": "unknown", "negation_cues": negation_cues,
            "event_status": event_status, "time_text": None,
        },
        "facets": facets, "evidence_cues": cues,
        "evidence": {"span": passage["span"], "quote_match": passage.get("metadata", {}).get("quote_match", "exact"),
                     "source_identity_status": passage.get("metadata", {}).get("source_identity_status", "legacy_source_reference")},
        "review": {"status": "unreviewed_draft", "method": "lexical_draft_v1", "is_gold": False, "reviewer": None, "notes": notes},
    }


def validate_claim(record: dict) -> list[str]:
    """Return structural and evidence errors; never silently repair a claim."""
    import jsonschema
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = [f"{'.'.join(map(str, e.absolute_path)) or '$'}: {e.message}"
              for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(record), key=lambda e: str(e.absolute_path))]
    text = record.get("text_es", "")
    for cue in record.get("evidence_cues", []):
        start, end = cue.get("start", -1), cue.get("end", -1)
        if not (0 <= start < end <= len(text)) or text[start:end] != cue.get("text"):
            errors.append("evidence_cues: cue text does not match its source span")
    if record.get("review", {}).get("is_gold") and record.get("review", {}).get("status") != "adjudicated":
        errors.append("review: gold requires adjudication")
    if record.get("review", {}).get("status") in {"reviewed", "adjudicated"} and not record.get("review", {}).get("reviewer"):
        errors.append("review: reviewed records require a named reviewer identifier")
    return errors
