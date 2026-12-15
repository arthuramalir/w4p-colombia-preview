"""Replay one documented governance case from a portable excerpt and saved output."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


CASE_PATH = Path(__file__).with_name("data") / "milk_buyer_case.json"


def load_case(path: Path = CASE_PATH) -> dict:
    case = json.loads(path.read_text(encoding="utf-8"))
    source = case["source"]
    text = source["text_es"]
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != source["text_sha256"]:
        raise ValueError("The case excerpt has changed since extraction.")
    for proposition in case["extraction"]["propositions"]:
        for span in proposition["evidence"]:
            start, end = span["start"], span["end"]
            if not (0 <= start < end <= len(text) and text[start:end] == span["text"]):
                raise ValueError(f"Evidence mismatch for {proposition['id']}.")
    return case


def case_markdown(case: dict) -> str:
    """Render the English decision trace with the original output and evidence."""
    source = case["source"]
    extraction = case["extraction"]
    lines = [f"# {case['title']}", ""]
    for i, step in enumerate(case["steps"], start=1):
        lines.extend([f"## {i}. {step['title']}", "", f"*{step['status']}*", ""])
        if i == 2:
            for p in extraction["propositions"]:
                lines.extend([f"> {p['reading_en']}", ""])
        lines.extend([step["body"], ""])
        if i == 4:
            for item in case["actor_context"]["mentions"]:
                lines.extend([f"- Passage name match · {item['label']} (`{item['actor_id']}`)"])
            for item in case["actor_context"]["recorded_actors"]:
                lines.extend([f"- Recorded {item['role']} · {item['label']} (`{item['actor_id']}`) on `{item['record_key']}`"])
            lines.append("")
        if i == 6:
            lines.extend([case["feedback"]["record"], "", case["feedback"]["review"], "", case["feedback"]["status"], ""])
    lines.extend([
        "## Source and extraction", "",
        f"{source['record_title_en']}, PDF viewer page {source['viewer_page']}. "
        f"Programme record `{source['record_key']}`, attachment {', '.join(source['attachment_ids'])}.", "",
        f"PDF file `{source['pdf_filename']}`", "", f"Passage `{source['passage_id']}`", "",
        "Exact Spanish excerpt", "", "```text", source["text_es"], "```", "",
        f"Saved model `{extraction['model']}`, prompt `{extraction['prompt_version']}`, run `{extraction['run_id']}`.", "",
    ])
    return "\n".join(lines)
