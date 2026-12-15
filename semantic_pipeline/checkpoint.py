"""Read the three portable exhibits for the bounded governance demonstration."""
from __future__ import annotations

import json
from pathlib import Path

from .governance_case import load_case
from .meaning_review import load_review


DATA = Path(__file__).with_name("data")


def load_checkpoint():
    case = load_case()
    review = load_review()
    retry = json.loads((DATA / "bounded_retry_audit.json").read_text(encoding="utf-8"))
    if case["extraction"]["run_id"] != review["run_id"] or review["run_id"] != retry["parent_run"]:
        raise ValueError("The case, meaning review and retry audit refer to different original runs.")

    reviewed = {item["proposition_id"]: item for item in review["reviews"]}
    for proposition in case["extraction"]["propositions"]:
        card = reviewed.get(proposition["id"])
        if (card is None or card["source_text_sha256"] != case["source"]["text_sha256"]
                or card["model"]["reading_en"] != proposition["reading_en"]):
            raise ValueError("The worked case and meaning review disagree about the saved extraction.")
    failed_ids = {row["passage_id"] for row in retry["rows"]}
    retained_ids = {card["passage_id"] for card in review["reviews"]}
    if failed_ids & retained_ids or len(failed_ids) != len(retry["rows"]):
        raise ValueError("The rejected and retained passage sets or retry identities are inconsistent.")
    if (len(failed_ids) != retry["paired_passages"]
            or review["population"]["passages_with_output"] != retry["original_passages_with_propositions"]):
        raise ValueError("The exhibits disagree about the number of passages reviewed.")
    return case, review, retry
