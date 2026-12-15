"""Bounded conversion of AlphaBeta predicate edges into source-linked claims.

The converter consumes the actual semantic edge, not the saved hand annotations.
It does not translate arbitrary Spanish arguments. Spanish phrases and a
separately labelled passage gloss remain available when its English lexicon
cannot supply a faithful argument. Source evidence is sentence-level.
"""
from __future__ import annotations

import hashlib
import re
from urllib.parse import unquote

from .methods import align_extraction

VERSION = "hyperbase_domain_rules_v1"
MAX_EDGE_CHARS = 50000
MAX_DEPTH = 100

# Surface forms actually handled; unknown predicates explicitly abstain.
VERBS = {
    "mejoró": ("improved", "reported_action", "reported_action"),
    "mejoraron": ("improved", "reported_action", "reported_action"),
    "adquirió": ("acquired", "reported_action", "reported_action"),
    "compró": ("bought", "reported_action", "reported_action"),
    "realizó": ("carried out", "reported_action", "reported_action"),
    "realizaron": ("carried out", "reported_action", "reported_action"),
    "desarrolló": ("took place", "reported_action", "reported_action"),
    "implementó": ("implemented", "reported_action", "reported_action"),
    "implementaron": ("implemented", "reported_action", "reported_action"),
    "recibieron": ("received", "reported_action", "reported_action"),
    "participaron": ("participated in", "reported_action", "reported_action"),
    "involucrando": ("involving", "reported_state", "context"),
    "refleja": ("is reflected in", "reported_state", "context"),
    "existe": ("exists", "reported_state", "context"),
    "tiene": ("has", "reported_state", "resource"),
    "tener": ("have", "unknown", "context"),
    "alineados": ("are aligned with", "reported_state", "context"),
    "dificultando": ("makes difficult", "reported_state", "barrier"),
    "dificulta": ("makes difficult", "reported_state", "barrier"),
    "impide": ("prevents", "reported_state", "barrier"),
    "solicitan": ("request", "reported_state", "context"),
    "muestra": ("is reported as showing", "reported_state", "explanation"),
    "trasciende": ("extends beyond", "reported_state", "explanation"),
    "empieza": ("begins", "reported_state", "context"),
    "fue": ("was", "reported_state", "context"),
    "sea": ("may be", "unknown", "context"),
    "beneficien": ("would benefit", "expected_outcome", "context"),
    "impacten": ("would affect", "expected_outcome", "context"),
    "reduzcan": ("would reduce", "expected_outcome", "context"),
    "analizar": ("examine", "proposed", "proposed_response"),
    "implementar": ("implement", "proposed", "proposed_response"),
    "crear": ("create", "proposed", "proposed_response"),
    "proporcionar": ("provide", "proposed", "proposed_response"),
    "comprender": ("understand", "proposed", "proposed_response"),
    "armonizar": ("align", "unknown", "context"),
    "medir": ("measure", "unknown", "context"),
    "tomar": ("take", "unknown", "context"),
    "prestar": ("provide", "unknown", "context"),
    "responder": ("respond to", "unknown", "context"),
    "teniendo": ("taking into account", "unknown", "context"),
    "considerando": ("considering", "unknown", "context"),
    "asociadas": ("associated with", "reported_state", "context"),
    "negociado": ("negotiated", "unknown", "context"),
    "identificadas": ("identified", "unknown", "context"),
}
PHRASES = {
    "capacidad": "capacity", "dinero": "money", "servicios": "services",
    "pagos": "payments", "barreras": "barriers", "alternativas": "alternatives",
    "cuidado": "care", "formación": "training", "productores": "producers",
    "productoras": "women producers", "motocarguero": "motor cargo cart",
    "estándar": "standard", "mejora": "improvement", "calidad": "quality",
    "leche": "milk", "compradores": "buyers",
}


def parse_edge(text: str):
    """Read a bounded parenthesised edge; atoms are never evaluated as code."""
    if len(text) > MAX_EDGE_CHARS:
        raise ValueError("Edge exceeds bounded converter input limit")
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    position = 0

    def read(depth=0):
        nonlocal position
        if depth > MAX_DEPTH or position >= len(tokens):
            raise ValueError("Malformed or excessively nested semantic edge")
        token = tokens[position]
        position += 1
        if token == "(":
            result = []
            while position < len(tokens) and tokens[position] != ")":
                result.append(read(depth + 1))
            if position >= len(tokens) or not result:
                raise ValueError("Unclosed or empty semantic edge")
            position += 1
            return result
        if token == ")":
            raise ValueError("Unexpected closing parenthesis")
        return token

    result = read()
    if position != len(tokens):
        raise ValueError("Trailing semantic edge content")
    return result


def atoms(node):
    if isinstance(node, str):
        return [node]
    return [atom for item in node for atom in atoms(item)]


def _word(atom):
    return unquote(atom.split("/", 1)[0]).replace("_", " ")


def _tag(atom):
    return atom.split("/", 1)[1] if "/" in atom else ""


def phrase(node):
    # This is edge order, not asserted original word order or a translation.
    return " ".join(_word(a) for a in atoms(node) if _word(a) not in {"+", ":", ",", "."})


def _head(node):
    tokens = atoms(node)
    predicates = [a for a in tokens if _tag(a).startswith("P")]
    if len(predicates) != 1 or any(not _tag(a).startswith(("P", "M")) for a in tokens):
        return None
    return predicates[0], tokens


def _english(node):
    if node is None:
        return None
    tokens = atoms(node)
    # Proper names are preserved, without manufacturing a translation.
    if all(_tag(a).startswith("Cp") for a in tokens):
        return phrase(node).upper() if len(tokens) == 1 else phrase(node)
    meaningful = [_word(a) for a in tokens if not _tag(a).startswith("M")]
    if len(meaningful) == 1:
        return PHRASES.get(meaningful[0])
    return None


def convert_hyperbase(passage: dict, parsed_record: dict | None) -> dict:
    """Convert supported actual predicate edges; partial coverage stays visible."""
    from .extraction_schema import make_result
    result = make_result(passage, VERSION)
    result["metadata"].update({
        "converter_version": VERSION, "evidence_granularity": "parser_sentence",
        "english_argument_coverage": "bounded dictionary and proper names; otherwise null",
        "passage_gloss_en": passage.get("gloss_en"),
        "passage_gloss_role": "existing reading aid, not proposition-specific translation or converter input",
        "rule_trace": [], "unsupported_predicates": [], "working_status": "automatic_unreviewed_draft",
    })
    if not parsed_record:
        result.update(status="not_run", errors=["No saved Hyperbase parse for this passage"])
        return result
    if parsed_record.get("passage_id") not in {None, passage["passage_id"]}:
        result.update(status="failed", errors=["Saved parse passage ID does not match"])
        return result
    seen = set()
    for sentence_number, parsed in enumerate(parsed_record.get("parses", [])):
        if parsed.get("failed"):
            result["errors"].append(f"Sentence {sentence_number}: parser flagged failure")
            continue
        alignment = align_extraction(parsed.get("text", ""), passage["text_es"])
        if alignment["status"] not in {"exact", "normalized"}:
            result["errors"].append(f"Sentence {sentence_number}: source alignment {alignment['status']}")
            continue
        try:
            tree = parse_edge(parsed.get("edge", ""))
        except ValueError as error:
            result["errors"].append(f"Sentence {sentence_number}: {error}")
            continue
        start, end = alignment["start"], alignment["end"]

        def visit(node, proposal=False, uncertain=False, path="root"):
            if not isinstance(node, list):
                return
            head = _head(node[0])
            next_proposal, next_uncertain = proposal, uncertain
            if head:
                predicate, head_tokens = head
                word = _word(predicate).lower()
                qualifiers = [_word(a).lower() for a in head_tokens if a != predicate]
                negative = any(w in {"no", "nunca", "sin"} for w in qualifiers)
                conditional = any(w in {"pueden", "puede", "podría", "podrían", "si", "aunque"} for w in qualifiers)
                next_uncertain = uncertain or conditional or negative
                if word not in VERBS:
                    result["metadata"]["unsupported_predicates"].append(word)
                else:
                    relation, status, role = VERBS[word]
                    next_proposal = proposal or status == "proposed"
                    if proposal:
                        status, role = "proposed", "proposed_response"
                    elif (uncertain or conditional) and status == "reported_action":
                        status, role = "unknown", "context"
                    if negative:
                        relation = "not: " + relation
                        if status == "reported_action":
                            status, role = "reported_state", "barrier"
                        elif status == "reported_state":
                            role = "barrier"
                    suffix = _tag(predicate).split(".", 1)[1] if "." in _tag(predicate) else ""
                    args = node[1:]
                    subject = next((arg for i, arg in enumerate(args) if i < len(suffix) and suffix[i] == "s"), None)
                    obj = next((arg for i, arg in enumerate(args) if i < len(suffix) and suffix[i] == "o"), None)
                    # Copular/existential relations may use x/r instead of o.
                    if obj is None and args:
                        obj = next((arg for arg in args if arg is not subject and not (isinstance(arg, list) and _head(arg[0]))), None)
                    signature = (sentence_number, path, word)
                    if signature not in seen:
                        seen.add(signature)
                        subject_en, object_en = _english(subject), _english(obj)
                        claim_id = "hb_" + hashlib.sha256((passage["passage_id"] + repr(signature)).encode()).hexdigest()[:20]
                        result["propositions"].append({
                            "id": claim_id, "subject_en": subject_en, "relation_en": relation,
                            "object_en": object_en,
                            "reading_en": f"{subject_en or 'Subject untranslated or unspecified'} — {relation} — {object_en or 'argument retained in Spanish'}.",
                            "subject_es": phrase(subject) if subject is not None else None,
                            "relation_es": phrase(node[0]), "object_es": phrase(obj) if obj is not None else None,
                            "reading_es": phrase(node), "role": role, "event_status": status,
                            "attribution": {"source_voice": passage.get("source_voice", "unknown"),
                                            "reporter_en": "Institutional report" if passage.get("source_kind") == "document" else "Recorded account",
                                            "speaker_en": None, "about_en": subject_en},
                            "negated": negative, "negation_en": ["Explicit negation modifies this predicate."] if negative else [],
                            "conditions_en": (["Nested under a proposed response; not evidence of delivery."] if proposal else []) +
                                             (["Modal or conditional context; factual delivery is not established."] if uncertain or conditional else []),
                            "time_en": None,
                            "evidence": [{"start": start, "end": end, "text": passage["text_es"][start:end]}],
                        })
                        result["metadata"]["rule_trace"].append({"proposition_id": claim_id, "predicate": predicate,
                            "head": phrase(node[0]), "argument_roles": suffix, "path": path,
                            "rules": ["predicate_argument_roles", "bounded_verb_lexicon", "sentence_source_alignment"] +
                                     (["predicate_negation"] if negative else []) + (["inherited_proposal_scope"] if proposal else [])})
            # Recurse into args only for clauses: modifier head is not another claim.
            children = node[1:] if head else node
            for i, child in enumerate(children):
                visit(child, next_proposal, next_uncertain, path + f".{i}")

        visit(tree)
    unsupported = sorted(set(result["metadata"]["unsupported_predicates"]))
    result["metadata"]["unsupported_predicates"] = unsupported
    if unsupported:
        result["errors"].append("Unsupported predicates were not converted: " + ", ".join(unsupported))
    # Bounded translation and sentence-level evidence are always declared partial.
    result["status"] = "partial" if result["propositions"] else "failed"
    if not result["propositions"] and not result["errors"]:
        result["errors"].append("No supported predicate-argument construction found")
    return result
