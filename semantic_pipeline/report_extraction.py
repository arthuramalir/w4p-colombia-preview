"""Write a source-validated execution report and automatic-group snapshots."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from .automatic_results import AUTO, ROOT, SAMPLE, cluster_propositions, flatten, load_run


def report(root=ROOT, run_id=None):
    root = Path(root)
    run = load_run(root, run_id)
    if not run.get("manifest"):
        raise ValueError("A readable run manifest is required")
    # load_run checks the run ID and resolved containment before reading it.
    output = root / AUTO / run["run_id"]
    passages = [json.loads(line) for line in (root / SAMPLE).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    summary = {}
    sections = []
    lines = ["# Automatic extraction: execution and coverage", "",
             f"Run: `{run['run_id']}`. Status: **{run['manifest'].get('status', 'unknown')}**.", "",
             "These are actual generated draft outputs. Counts and source matching do not measure interpretation accuracy.", "",
             "| Method | Saved passage results | Passages with output | Propositions / cues | Status counts |",
             "|---|---:|---:|---:|---|"]
    for method, results in run["results"].items():
        states = dict(Counter(r["status"] for r in results.values()))
        count = sum(len(r["propositions"]) for r in results.values())
        covered = sum(bool(r["propositions"]) for r in results.values())
        summary[method] = {"saved_results": len(results), "passages_with_output": covered,
                           "propositions_or_cues": count, "statuses": states}
        lines.append(f"| {method} | {len(results)} | {covered} | {count} | {states} |")
        frame = flatten({method: results}, passages)
        grouped = cluster_propositions(frame)
        grouped["groups"].to_csv(output / f"{method}_groups.csv", index=False)
        grouped["rows"].to_json(output / f"{method}_group_members.jsonl", orient="records", lines=True, force_ascii=False)
        summary[method]["grouping"] = grouped["metadata"]
        sections.extend(["", f"## {method}: candidate groups", "",
                      f"{len(grouped['groups'])} automatically formed groups; labels are representative member readings.", ""])
        for group in grouped["groups"].itertuples():
            sections.append(f"- {group.label} — {group.propositions} propositions/cues, {group.passages} passages, {group.sources} distinct source units.")
    lines.extend(sections)
    lines.extend(["", "## Reading rules", "",
                  "- Lexical outputs are cue mentions, not extracted semantic relations.",
                  "- Hyperbase partial output has bounded English translation and sentence-level evidence; a failed conversion can mean an unsupported construction rather than a parser execution error.",
                  "- LLM quotations may match exactly or uniquely after whitespace normalisation. Stored text and offsets always reference the exact original source.",
                  "- Rejected quotations, unknown fields and extraction failures remain in the method result files. A missing output does not establish that a phenomenon is absent.",
                  "- Assistant annotations were not supplied as model answers or group labels. They are development references rather than independent gold.",
                  "- Automatic groups are geometric candidates, not measured agreement, conflict, causal effects or validated wickedness scores.",
                  "- This sample is now development material; subsequent accuracy assessment needs a fresh source group."])
    if run["warnings"]:
        lines.extend(["", "## Loader warnings", ""] + ["- " + w for w in run["warnings"]])
    snapshot = {"run_id": run["run_id"], "run_status": run["manifest"].get("status"),
                "methods": summary, "loader_warnings": run["warnings"], "semantic_accuracy": None,
                "grouping_code_sha256": hashlib.sha256(Path(__file__).with_name("automatic_results.py").read_bytes()).hexdigest()}
    (output / "execution_summary.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output / "report.md"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    print(report(run_id=args.run_id))
