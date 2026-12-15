"""A small evidence graph and an inspectable training-access query.

The graph stores assertions and documentary associations, not inferred social
relationships. Lexical query routing is deliberately a draft baseline.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

from .identity import stable_id


def _id(kind: str, *parts: object) -> str:
    return stable_id(kind, *parts)


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower())
                   if not unicodedata.combining(c))


TRAINING = r"\b(formacion|capacit\w*|taller(?:es)?|aprendizaje|asistencia tecnica|curso(?:s)?)\b"
TRAINING_EXPLICIT = r"\b(formacion|capacit\w*|aprendizaje|asistencia tecnica|curso(?:s)?)\b"
BARRIER = r"\b(barrera\w*|dificult\w*|limitacion\w*|impid\w*|imped\w*|obstacul\w*|restric\w*|falta\w*|carga\w*)\b|\bno (?:pued\w*|tienen acceso|cuentan)\b"
PROPOSAL = r"\b(propon\w*|propuest\w*|se busca|se espera|se requiere|implementar|crear|brindar|ofrecer|fortalecer|examinar|explorar)\b"
ACTION = r"\b(se capacito|se formo|se realizo|se desarrollo|se implemento|realizaron|desarrollaron|recibieron|participaron|asistieron|implementaron|llevo a cabo|se han realizado|se ha realizado)\b|\b(?:ha|han) (?:tenido|recibido|desarrollado)\b.{0,70}\b(?:formacion|capacit\w*|talleres)\b"
NEGATED_ACTION = r"\b(no|nunca|sin)\b.{0,45}\b(realiz\w*|implement\w*|recibi\w*|asist\w*|desarroll\w*|capacit\w*)\b"
CONCEPTS = {
    "care": r"\b(cuidad\w*|hijos?|ninos?|ninas?|crianza|trabajo domestico|responsabilidades domesticas)\b",
    "schedules": r"\b(horarios?|jornadas?|disponibilidad de tiempo|falta de tiempo)\b",
    "transport": r"\b(transporte|movilidad|traslados?|distancias?|vias)\b",
    "financial_access": r"\b(costos?|dinero|recursos economicos|financi\w*|credito\w*)\b",
    "digital_access": r"\b(internet|conectividad|digital\w*)\b",
}


def _record_keys(passage: dict) -> list[str]:
    result = passage.get("source_record_keys") or [passage.get("source_record_key", "")]
    return sorted(set(str(x) for x in result if x))


def _mapping(root: Path) -> tuple[dict, dict]:
    """Load existing API-derived actor identities and explicit record incidence."""
    actors, associations = {}, {}
    node_path, incidence_path = root / "analysis/hypergraph_nodes.csv", root / "analysis/hypergraph_incidence.csv"
    if not node_path.exists() or not incidence_path.exists():
        return actors, associations
    import perception_analysis as pa
    with node_path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["node_type"] in {"w4p_entity", "external_entity", "network", "prototype"}:
                actors[row["node_id"]] = {"id": row["node_id"], "type": row["node_type"],
                                          "label": pa.redact(row["label"])}
    with incidence_path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["node_id"] not in actors:
                continue
            rid = row["source_record_id"]
            try:
                rid = str(int(float(rid)))
            except ValueError:
                pass
            key = row["source_endpoint"] + ":" + rid
            value = {"actor_id": row["node_id"], "role": row["role"], "record_key": key}
            bucket = associations.setdefault(key, [])
            if value not in bucket:
                bucket.append(value)
    return actors, associations


def _mention_spans(text: str, actor: dict) -> list[dict]:
    label = actor["label"].strip()
    aliases = [label] if len(label) >= 5 else []
    aliases += re.findall(r"\(([A-Z][A-Z0-9-]{2,15})\)", label)
    generic = {"ASOCIACION", "CORPORACION", "SECRETARIA", "COOPERATIVA", "MUJERES", "AGRICOLA", "AGROPECUARIA", "COLOMBIA", "NECOCLI", "SOSTENIBLE", "CATIVO", "AMIGOS", "CAMPESINOS", "PAZ"}
    # Recorded acronym tokens and a final dash-separated short name are useful
    # candidates, but are not a reviewed entity-resolution decision.
    aliases += [a for a in re.findall(r"\b[A-Z][A-Z0-9-]{2,15}\b", label) if a not in generic]
    tail = re.split(r"\s[-–—]\s", label)[-1].strip()
    if tail != label and re.fullmatch(r"[\w-]{4,20}", tail):
        aliases.append(tail)
    first = label.split()[0] if label else ""
    if re.fullmatch(r"[A-Z][A-Z0-9-]{3,15}", first) and first not in {"ASOCIACION", "CORPORACION", "SECRETARIA", "COOPERATIVA", "MUJERES"}:
        aliases.append(first)
    spans = []
    for alias in sorted(set(aliases), key=len, reverse=True):
        for hit in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text, re.I):
            item = {"start": hit.start(), "end": hit.end(), "text": hit.group(), "alias": alias,
                    "match_type": "full_recorded_name" if alias == label else "recorded_name_alias_candidate"}
            if not any(s["start"] <= hit.start() and hit.end() <= s["end"] for s in spans):
                spans.append(item)
    return spans


def build_evidence_graph(root: Path, passages: list[dict], claims: list[dict]) -> dict:
    """Preserve claims, passages, documents and existing actor associations."""
    actors, associations = _mapping(root)
    nodes, edges = {}, {}

    def node(identifier, kind, **attributes):
        nodes.setdefault(identifier, {"id": identifier, "type": kind, **attributes})

    def edge(source, relation, target, **attributes):
        identifier = _id("edge", source, relation, target, attributes.get("role", ""))
        edges[identifier] = {"id": identifier, "source": source, "relation": relation,
                             "target": target, **attributes}

    by_passage = {}
    for claim in claims:
        by_passage.setdefault(claim["passage_id"], []).append(claim)
    for p in passages:
        pid, did = p["passage_id"], p["document_id"]
        node(did, "document", source_kind=p.get("source_kind"))
        node(pid, "passage", text_es=p["text_es"], source_field=p.get("source_field"),
             span=p.get("span"), split=p.get("split"))
        edge(pid, "passage_in_document", did, status="source_structure")
        for claim in by_passage.get(pid, []):
            cid = claim["claim_id"]
            node(cid, "claim", draft=claim, review_status=claim.get("review", {}).get("status", "unreviewed"))
            edge(cid, "supported_by_passage", pid, status="text_alignment_only")
            for facet, values in claim.get("facets", {}).items():
                for value in values:
                    concept_id = _id("concept", facet, value)
                    node(concept_id, "concept", facet=facet, label=value)
                    cue_spans = [cue for cue in claim.get("evidence_cues", [])
                                 if cue["facet"] == facet and cue["label"] == value]
                    edge(cid, "has_" + facet + "_cue", concept_id, spans=cue_spans,
                         status="unreviewed_lexical_cue" if cue_spans else "record_context; not necessarily asserted in the passage")
        identity_status = p.get("metadata", {}).get("source_identity_status", "unknown")
        certain_keys = _record_keys(p) if identity_status in {"resolved", "record_field_identified"} else []
        for key in certain_keys:
            node(key, "programme_record")
            edge(pid, "source_record", key, status="documentary_association")
            for association in associations.get(key, []):
                actor = actors[association["actor_id"]]
                node(actor["id"], "mapping_actor", label=actor["label"], mapping_type=actor["type"])
                edge(key, "recorded_actor_association", actor["id"], role=association["role"],
                     status="recorded_association; no delivery, exposure or causal inference")
        for aid, actor in actors.items():
            mentions = _mention_spans(p["text_es"], actor)
            if mentions:
                node(aid, "mapping_actor", label=actor["label"], mapping_type=actor["type"])
                edge(pid, "mentions_mapping_actor", aid, spans=mentions,
                     status="exact recorded-name or alias text; entity resolution and role require review")
    return {"schema_version": "1.0", "interpretation_status": "draft_unreviewed",
            "nodes": list(nodes.values()), "edges": list(edges.values()),
            "boundaries": ["Source assertions are not independently verified events.",
                           "Same-record actors are not automatically providers or speakers.",
                           "Similarity is not an observed relationship."]}


def training_participation_query(passages: list[dict], claims: list[dict], graph: dict) -> dict:
    """Run a transparent lexical route through the graph; never invent delivery."""
    claim_of = {}
    for c in claims:
        claim_of.setdefault(c["passage_id"], []).append(c)
    nodes = {n["id"]: n for n in graph["nodes"]}
    outgoing = {}
    for e in graph["edges"]:
        outgoing.setdefault(e["source"], []).append(e)
    groups = {key: [] for key in ["reported_barriers", "proposed_responses", "other_training_proposals", "reported_actions",
                                  "reported_outcomes", "related_response_candidates", "needs_context", "source_ambiguities"]}
    for p in passages:
        text = _fold(p["text_es"])
        training, barrier = bool(re.search(TRAINING, text)), bool(re.search(BARRIER, text))
        cs = claim_of.get(p["passage_id"], [])
        types = set()
        for c in cs:
            prop = c.get("proposition", {})
            types.add(prop.get("claim_type") or c.get("claim_type") or "")
        meta = p.get("metadata", {})
        types.add(meta.get("legacy", {}).get("claim_type", ""))
        proposal = "proposed_action" in types or "expected_outcome" in types or bool(re.search(PROPOSAL, text))
        # A workshop can be Listening or consultation. Require explicit training
        # language before treating a past activity as a reported training action.
        performed = bool(re.search(TRAINING_EXPLICIT, text)) and bool(re.search(ACTION, text)) and not re.search(NEGATED_ACTION, text)
        concepts = [key for key, pattern in CONCEPTS.items() if re.search(pattern, text)]
        if not training and not (proposal and "care" in concepts):
            continue
        categories = []
        if training and barrier:
            categories.append("reported_barriers")
        if training and proposal:
            categories.append("proposed_responses" if concepts else "other_training_proposals")
        if training and performed and not proposal:
            categories.append("reported_actions")
        if re.search(TRAINING_EXPLICIT, text) and "measured_outcome" in types and not proposal:
            categories.append("reported_outcomes")
        if not training:
            categories.append("related_response_candidates")
        if not categories or (performed and proposal):
            categories.append("needs_context")
        identity_status = meta.get("source_identity_status", "unknown")
        if identity_status not in {"resolved", "record_field_identified"}:
            categories = ["source_ambiguities"]
        mentions, recorded = [], []
        for e in outgoing.get(p["passage_id"], []):
            if e["relation"] == "mentions_mapping_actor":
                mentions.append({"id": e["target"], "label": nodes[e["target"]]["label"],
                                 "basis": e["status"], "spans": e["spans"]})
            if e["relation"] == "source_record":
                for ae in outgoing.get(e["target"], []):
                    if ae["relation"] == "recorded_actor_association":
                        recorded.append({"id": ae["target"], "label": nodes[ae["target"]]["label"],
                                         "role": ae["role"], "record_key": e["target"], "basis": ae["status"]})
        entry = {"passage_id": p["passage_id"], "document_id": p["document_id"],
                 "legacy_claim_ids": p.get("legacy_claim_ids", []),
                 "text_es": p["text_es"], "gloss_en": p.get("gloss_en"),
                 "source_pdf": p.get("source_pdf"), "source_page": p.get("source_page"),
                 "source_field": p.get("source_field"), "source_record_keys": _record_keys(p),
                 "source_voice": p.get("source_voice"), "concepts": concepts,
                 "review_status": "draft_query_routing_unreviewed", "training_explicit": training,
                 "source_identity_status": identity_status,
                 "mapping_actors_mentioned": mentions, "mapping_actors_same_record": recorded,
                 "territories": p.get("metadata", {}).get("territories", []),
                 "unknowns": ["No independently verified delivery or effect is established by this query.",
                              "The role of a mentioned or associated actor needs passage-level review."]}
        for category in categories:
            groups[category].append(entry)
    candidates = []
    for barrier in groups["reported_barriers"]:
        for response in groups["proposed_responses"] + groups["related_response_candidates"]:
            shared = sorted(set(barrier["concepts"]) & set(response["concepts"]))
            if not shared or barrier["passage_id"] == response["passage_id"]:
                continue
            candidates.append({"barrier_passage_id": barrier["passage_id"], "response_passage_id": response["passage_id"],
                               "shared_concepts": shared, "status": "comparison_candidate_unreviewed",
                               "cross_source": barrier["document_id"] != response["document_id"],
                               "territories_barrier": barrier["territories"], "territories_response": response["territories"],
                               "meaning": "Shared subject matter only; not a delivered response to this barrier or the same historical episode."})
    return {"question": "What barriers to training participation are described, which responses are proposed, which actions are reported, and which Mapping actors are explicitly connected?",
            "scope": "Selected evaluation passages only; not an exhaustive search of the programme.",
            "method": "Transparent Spanish lexical routing + legacy claim type + typed graph traversal; unreviewed baseline.",
            "results": groups,
            "response_barrier_candidates": candidates,
            "counts": {k: len(v) for k, v in groups.items()},
            "verified_delivery_count": None,
            "interpretation": "Related care proposals are candidates for comparison, not proof of a response to a particular training barrier."}
