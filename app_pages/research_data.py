"""Shared observed data for mapping/listening research. No invented links."""
from __future__ import annotations

import json
import hashlib
from itertools import combinations
from pathlib import Path

import pandas as pd
import streamlit as st

import perception_analysis as pa
from file_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ACTOR_TYPES = {"external_entity", "w4p_entity", "network", "prototype"}
SOURCE_LABELS = {
    "perceptions": "Listening · individual record",
    "session-listenings": "Listening · session report",
    "session-cocreations": "Co-creation · session report",
    "evaluation-kpis": "Evaluation · aggregate KPI",
    "protots": "Mapping · initiative",
}


def record_key(endpoint, native_id) -> str:
    try:
        native_id = str(int(float(native_id)))
    except (TypeError, ValueError):
        native_id = str(native_id)
    return f"{endpoint}:{native_id}"


def relation_names(value) -> list[str]:
    data = (value or {}).get("data", []) if isinstance(value, dict) else []
    if isinstance(data, dict):
        data = [data]
    return [str(r.get("attributes", {}).get("name", "")) for r in data or []
            if r.get("attributes", {}).get("name")]


def dates(values) -> pd.Series:
    return pd.to_datetime(values, errors="coerce", utc=True).dt.tz_convert(None).dt.normalize()


def load_data() -> dict:
    files = sorted((ROOT / "raw").glob("*.json")) + [
        ROOT / "analysis/hypergraph_nodes.csv", ROOT / "analysis/hypergraph_incidence.csv",
        ROOT / "analysis/embeddings/claims_index.csv", ROOT / "redact_names.json",
    ]
    return _load(tuple((str(p), fingerprint(p)) for p in files))


@st.cache_data(show_spinner=False, max_entries=8)
def _load(fingerprints: tuple) -> dict:
    nodes = pd.read_csv(ROOT / "analysis/hypergraph_nodes.csv").fillna("")
    nodes["label"] = nodes["label"].astype(str).map(pa.redact)
    nodes = nodes[~nodes.node_type.eq("perception")].copy()
    incidence = pd.read_csv(ROOT / "analysis/hypergraph_incidence.csv").fillna("")
    incidence["record_key"] = [record_key(e, i) for e, i in
                               zip(incidence.source_endpoint, incidence.source_record_id)]
    claims = pd.read_csv(ROOT / "analysis/embeddings/claims_index.csv").fillna("")
    claims["record_key"] = [record_key(e, i) for e, i in
                            zip(claims.source_endpoint, claims.source_record_id)]
    for col in ("source_sentence", "gloss_en", "source_record_name"):
        if col in claims:
            claims[col] = claims[col].astype(str).map(pa.redact)
    issue_of = claims.groupby("record_key").issue.agg(lambda s: sorted(set(s) - {"", "unmapped"})).to_dict()
    perceptions = pa.load_perceptions()
    perceptions["record_key"] = perceptions.record_id.map(lambda i: record_key("perceptions", i))
    perceptions["event_date"] = dates(perceptions.event_date)
    hits = pa.perception_issue_hits(perceptions)
    for rid, group in hits.groupby("record_id"):
        key = record_key("perceptions", rid)
        issue_of[key] = sorted(set(issue_of.get(key, [])) | set(group.issue))
    rows = []
    for path, _ in fingerprints:
        path = Path(path)
        if path.parent != ROOT / "raw":
            continue
        content = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(content, dict) or not isinstance(content.get("data"), list):
            continue
        for r in content["data"]:
            a = r.get("attributes", {})
            key = record_key(path.stem, r.get("id"))
            topics = relation_names(a.get("topics"))
            issues = set(issue_of.get(key, []))
            for topic in topics:
                bridge = pa.PERCEPTION_TOPIC_BRIDGE.get(topic, {})
                if bridge.get("issue"):
                    issues.add(bridge["issue"])
            raw_date = a.get("date") or a.get("quarter_date")
            rows.append({
                "record_key": key, "source_endpoint": path.stem,
                "source_record_id": r.get("id"),
                "label": f"Listening record #{r.get('id')}" if path.stem == "perceptions"
                         else pa.redact(str(a.get("name") or key)),
                "event_date": raw_date,
                "date_basis": "source date" if a.get("date") else
                              "reporting quarter" if a.get("quarter_date") else "undated",
                "created_at": a.get("createdAt"), "end_date": a.get("end_date"),
                "zones": relation_names(a.get("zones")),
                "networks": relation_names(a.get("network")),
                "topics": topics, "issues": sorted(issues),
                "source_type": SOURCE_LABELS.get(path.stem, "Mapping / institutional record"),
            })
    events = pd.DataFrame(rows).drop_duplicates("record_key")
    events["event_date"] = dates(events.event_date)
    events["end_date"] = dates(events.end_date)
    source_hashes = {str(Path(path).relative_to(ROOT)): digest for path, digest in fingerprints}
    snapshot = hashlib.sha256(json.dumps(source_hashes, sort_keys=True).encode()).hexdigest()[:12]
    return {"events": events, "nodes": nodes, "incidence": incidence,
            "claims": claims, "perceptions": perceptions, "hits": hits,
            "snapshot": snapshot, "source_fingerprints": source_hashes}


def filter_events(events: pd.DataFrame, context: dict, *, apply_issue=True) -> pd.DataFrame:
    mask = pd.Series(True, index=events.index)
    if context["zone"] != "All territories":
        mask &= events.zones.map(lambda z: context["zone"] in z)
    lo, hi = context["period"]
    dated = events.event_date.between(pd.Timestamp(lo), pd.Timestamp(hi))
    mask &= dated | (events.event_date.isna() & context["include_undated"])
    if apply_issue and context["issue"] != "All issues":
        mask &= events.issues.map(lambda v: context["issue"] in v)
    return events.loc[mask].copy()


def listening_view(data: dict, context: dict) -> pd.DataFrame:
    keys = set(filter_events(data["events"], context).record_key)
    return data["perceptions"][data["perceptions"].record_key.isin(keys)].copy()


def entity_records(data: dict, keys: set[str]) -> pd.DataFrame:
    inc = data["incidence"]
    return inc[inc.record_key.isin(keys) & inc.node_type.isin(ACTOR_TYPES)].copy()


def actor_links(data: dict, keys: set[str]) -> pd.DataFrame:
    inc = entity_records(data, keys)
    rows = []
    for key, group in inc.groupby("record_key"):
        for a, b in combinations(sorted(set(group.node_id)), 2):
            rows.append({"source": a, "target": b, "record_key": key})
    return pd.DataFrame(rows, columns=["source", "target", "record_key"])


def connection_table(data: dict, context: dict, entity_id: str) -> pd.DataFrame:
    """Documentary paths and thematic candidates, never inferred personal exposure."""
    scoped = filter_events(data["events"], context)
    memberships = entity_records(data, set(scoped.record_key))
    selected = memberships[memberships.node_id.eq(entity_id)]
    direct_keys = set(selected.record_key)
    actor_events = scoped[scoped.record_key.isin(direct_keys)]
    actor_issues = set(i for values in actor_events.issues for i in values)
    actor_zones = set(z for values in actor_events.zones for z in values)
    hit_map = data["hits"].groupby("record_id").issue.agg(set).to_dict()
    rows = []
    for p in listening_view(data, context).itertuples():
        if p.record_key in direct_keys:
            roles = sorted(set(selected.loc[selected.record_key.eq(p.record_key), "role"]))
            relation = "Same listening record"
            basis = f"{p.record_key} → incidence role: {', '.join(roles)} → {entity_id}"
            status = "Recorded association; no causal or exposure claim"
        else:
            overlap = actor_issues & hit_map.get(p.record_id, set())
            if not overlap or not actor_zones.intersection(p.zones):
                continue
            relation = "Thematic candidate · unreviewed"
            basis = f"Shared record-level territory and issue: {', '.join(sorted(overlap))}"
            status = "Lexical / documentary match; no participant–initiative link established"
        rows.append({"record_id": p.record_id, "relation": relation, "basis": basis,
                     "status": status, "record_key": p.record_key})
    return pd.DataFrame(rows, columns=["record_id", "relation", "basis", "status", "record_key"])
