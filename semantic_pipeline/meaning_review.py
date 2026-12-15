"""Inspect retained model interpretations in English, with no model service required."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .extraction_schema import source_hash

REVIEW = Path(__file__).with_name("data") / "meaning_review_v1.json"
RETAINED = {"completed", "partial"}
DIMENSIONS = ("event_status", "negation", "attribution", "readable_english", "conditions")


def load_review() -> dict:
    """Load the portable, versioned development review. Each row concerns one proposition."""
    return json.loads(REVIEW.read_text(encoding="utf-8"))


def _index(path: Path) -> dict:
    rows = {}
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                row = json.loads(line)
                key = row["passage_id"]
                if key in rows:
                    raise ValueError(f"Duplicate passage ID in {path.name}: {key}")
                rows[key] = row
    return rows


def _run_inputs(run_dir: Path):
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    return manifest, _index(run_dir / "passages.jsonl"), _index(run_dir / "llm.jsonl")


def _retained_rows(passages: dict, results: dict):
    for passage_id, result in results.items():
        if result["status"] not in RETAINED:
            if result["propositions"]:
                raise ValueError(f"Unexpected propositions on {result['status']} result for {passage_id}")
            continue
        passage = passages.get(passage_id)
        if (passage is None or result["source_text_sha256"] != source_hash(passage)
                or result["method"] != "multilingual_llm"):
            raise ValueError(f"Source or method mismatch for {passage_id}")
        seen = set()
        for prop in result["propositions"]:
            if prop["id"] in seen:
                raise ValueError(f"Duplicate proposition for {passage_id}")
            seen.add(prop["id"])
            if not prop["evidence"]:
                raise ValueError(f"No evidence for {prop['id']}")
            for span in prop["evidence"]:
                start, end = span["start"], span["end"]
                if not (type(start) is int and type(end) is int and
                        0 <= start < end <= len(passage["text_es"]) and
                        passage["text_es"][start:end] == span["text"]):
                    raise ValueError(f"Invalid evidence in run for {prop['id']}")
            yield passage, prop


def verify_review(review: dict, run_dir: Path) -> None:
    """Require matching baseline outputs, source identity, offsets and context anchors."""
    manifest, passages, results = _run_inputs(run_dir)
    if (manifest["run_id"] != review["run_id"] or
            manifest["contract"]["provider"]["model"] != review["model"]):
        raise ValueError("The review belongs to another run or model")
    retained = {(p["passage_id"], prop["id"]): prop for p, prop in _retained_rows(passages, results)}
    population = {"retained_propositions": len(retained),
                  "passages_with_output": len({key[0] for key in retained})}
    if population != review["population"]:
        raise ValueError("The retained population changed")
    reviewed = set()
    for card in review["reviews"]:
        pid, prop_id = card["passage_id"], card["proposition_id"]
        key = (pid, prop_id)
        if key in reviewed or key not in retained:
            raise ValueError(f"Missing or duplicate review target {prop_id}")
        reviewed.add(key)
        passage, prop = passages[pid], retained[key]
        viewer_page = passage.get("source_page")
        if viewer_page is not None:
            viewer_page += 1
        if (source_hash(passage) != card["source_text_sha256"] or
                viewer_page != card["viewer_page"] or
                any(passage[k] != card[k] for k in ("source_record_key", "source_field", "source_voice")) or
                card.get("context_anchor_es", "") not in passage.get("context_es", "")):
            raise ValueError(f"Source or context changed for {prop_id}")
        if any(prop[k] != value for k, value in card["model"].items()):
            raise ValueError(f"The retained interpretation changed for {prop_id}")
        if len(card["evidence"]) != len(prop["evidence"]):
            raise ValueError(f"Evidence count changed for {prop_id}")
        for expected, span in zip(card["evidence"], prop["evidence"]):
            digest = hashlib.sha256(span["text"].encode("utf-8")).hexdigest()
            if (span["start"] != expected["start"] or span["end"] != expected["end"] or
                    digest != expected["text_sha256"] or
                    (expected["text"] is not None and expected["text"] != span["text"])):
                raise ValueError(f"Model evidence changed for {prop_id}")


def inspection_cues(proposition: dict) -> dict[str, str]:
    """Suggest checks using the model's own evidence and reading. Each cue needs interpretation."""
    evidence = " ".join(span["text"] for span in proposition["evidence"])
    es = " ".join(evidence.lower().split())
    en = (proposition.get("reading_en") or "").lower()
    cues = {}
    if proposition["event_status"] in {"reported_action", "reported_outcome"} and re.search(
        r"\b(debe[n]?|buscamos|puede[n]?|podría[n]?|para que)\b|"
        r"^\W*(organizar|implementar|lograr|asegurar|priorizar|obtener)\b", es
    ):
        cues["event_status"] = "The source quote contains a goal, possibility, instruction or obligation cue. Check the completed-event label."
    en_negative = re.search(r"\b(no|not|never|cannot|unable|lack|lacks|lacking|without|absent|absence)\b|n['’]t\b", en)
    if proposition["negated"] is False and en_negative:
        cues["negation"] = "The English text contains a negative expression and the polarity flag is false. Check its scope."
    if proposition["negated"] is True and not en_negative and re.search(r"\b(no|sin|carece[n]?)\b", es):
        cues["negation"] = "The source quote and flag indicate negation. Check whether its scope is visible in the English sentence."
    if proposition.get("subject_en") and re.search(r"^(se capacitó|no tienen definido)\b", es):
        cues["attribution"] = "The quoted clause leaves the actor unnamed. Check any subject supplied in English."
    if re.search(r"\b(implementar|implementación|organizar|coordinación|capacitación|proceso[s]? de|presting|productors)\b", en):
        cues["readable_english"] = "The reading contains an untranslated term or a possible mistranslation."
    return cues


def make_queue(run_dir: Path) -> dict:
    """Generate a deterministic, local read-only review queue for retained results in any saved run."""
    manifest, passages, results = _run_inputs(run_dir)
    rows = []
    total = 0
    for passage, prop in _retained_rows(passages, results):
        total += 1
        cues = inspection_cues(prop)
        if cues:
            rows.append({"passage_id": passage["passage_id"], "proposition_id": prop["id"],
                         "model_reading_en": prop["reading_en"], "checks": cues})
    return {"run_id": manifest["run_id"], "retained_propositions": total,
            "queued_propositions": len(rows), "checks_by_dimension": dict(Counter(
                dimension for row in rows for dimension in row["checks"])), "queue": rows}


def _print_cards(review: dict, cards: list[dict]) -> None:
    print(f"English meaning review | {review['run_id']} | v{review['version']}")
    print(review["selection_en"])
    print(f"{len(cards)} selected for display from {review['population']['retained_propositions']} retained propositions.")
    for card in cards:
        print(f"\n{card['title_en']}\n{card['source_locator']}\n{card['proposition_id']}")
        print("Model draft:", card["model"]["reading_en"])
        print("Working reading:", card["candidate"]["reading_en"])
        print("Source in context:", card["source_reading_en"])
        print("Reported by / about:", card["candidate"]["attribution_en"])
        for finding in card["findings"]:
            print(f"  {finding['dimension']} ({finding['assessment']}): {finding['explanation_en']}")
        print("Still open:", card["uncertainty_en"])


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run-dir", type=Path, help="Verify the curated cards against this original run first.")
    mode.add_argument("--queue", type=Path, metavar="RUN_DIR", help="Queue retained readings with rule-based inspection cues from a saved run.")
    parser.add_argument("--dimension", choices=DIMENSIONS, help="Filter the curated cards by the meaning being assessed.")
    parser.add_argument("--json", action="store_true", help="Print structured data.")
    args = parser.parse_args(argv)
    if args.queue and args.dimension:
        parser.error("--dimension filters curated cards. Use it without --queue.")
    try:
        if args.queue:
            queue = make_queue(args.queue)
            if args.json:
                print(json.dumps(queue, ensure_ascii=False, indent=2))
            else:
                print(f"{queue['run_id']}: {queue['queued_propositions']} of {queue['retained_propositions']} retained propositions have a review cue.")
                print("The rule matches provide a reading order. All interpretations still need judgment.")
                for row in queue["queue"]:
                    print(f"\n{row['proposition_id']}\n{row['model_reading_en']}")
                    for dimension, check in row["checks"].items():
                        print(f"  {dimension}: {check}")
            return
        review = load_review()
        if args.run_dir:
            verify_review(review, args.run_dir)
        cards = [card for card in review["reviews"] if not args.dimension or
                 any(f["dimension"] == args.dimension for f in card["findings"])]
        if args.json:
            print(json.dumps({**review, "reviews": cards}, ensure_ascii=False, indent=2))
        else:
            _print_cards(review, cards)
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"Review unavailable: {exc}\n")


if __name__ == "__main__":
    main()
