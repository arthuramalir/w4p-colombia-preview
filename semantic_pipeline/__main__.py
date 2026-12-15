"""Run the bounded semantic evaluation without replacing dashboard artifacts."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from .graph import build_evidence_graph, training_participation_query
from .review import validate_reviews, write_review_html
from .sample import build_sample
from .schema import draft_claim, validate_claim

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "analysis/semantic_evaluation"


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def fingerprints(root: Path) -> dict:
    paths = [root / "analysis/semantic_evidence.csv", root / "analysis/embeddings/claims_index.csv",
             root / "analysis/pdf_page_manifest.csv", root / "analysis/pdf_record_links.csv",
             root / "raw/perceptions.json", root / "analysis/hypergraph_nodes.csv",
             root / "analysis/hypergraph_incidence.csv", root / "redact_names.json"]
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths if p.exists()}


def write_query_report(query: dict, output: Path):
    labels = {"reported_barriers": "Reported barriers to participation",
              "proposed_responses": "Proposed responses mentioning training",
              "other_training_proposals": "Other training proposals; no access-barrier connection established",
              "reported_actions": "Reported training actions",
              "reported_outcomes": "Reported measurements mentioning training",
              "related_response_candidates": "Related care proposals for comparison",
              "needs_context": "Passages requiring more context",
              "source_ambiguities": "Passages with unresolved source identity"}
    md = ["# Training participation: a first evidence query\n", query["question"] + "\n",
          "**Draft baseline, pending semantic and bilingual review.** " + query["scope"] + "\n",
          "This query uses explicit lexical cues, legacy claim labels and existing Mapping record associations. "
          "It does not identify verified delivery, causal effects, or who should receive funding. "
          "Category counts can overlap.\n"]
    sections = ["<p class='notice'><strong>Draft results for review.</strong> " + html.escape(query["scope"]) +
                " The routing is a transparent lexical baseline. An action reported in a document remains a report, "
                "and associated actors are not automatically its providers.</p>"]
    for key, entries in query["results"].items():
        md.append(f"\n## {labels[key]} ({len(entries)})\n")
        sections.append(f"<h2>{html.escape(labels[key])} <span>({len(entries)})</span></h2>")
        if not entries:
            message = "No passage was routed here in this sample. This does not establish absence in the programme."
            md.append(message + "\n")
            sections.append("<p>" + message + "</p>")
        for e in entries:
            source = e["source_pdf"] + f" · PDF viewer page {int(e['source_page']) + 1}" if e["source_pdf"] else "; ".join(e["source_record_keys"]) + " · " + str(e["source_field"])
            mentioned = "; ".join(a["label"] for a in e["mapping_actors_mentioned"]) or "No exact Mapping actor name matched in this passage."
            associated = "; ".join(f"{a['label']} ({a['role']}; {a['record_key']})" for a in e["mapping_actors_same_record"]) or "No actor association recovered for this source record."
            eng = e["gloss_en"] or "English gloss unavailable; bilingual review required."
            md += [f"\n### {', '.join(e['legacy_claim_ids']) or e['source_record_keys'][0]}\n",
                   eng + "\n", "> " + " ".join(e["text_es"].split()) + "\n",
                   f"Source: {source}. Source voice: `{e['source_voice']}`.\n",
                   f"Actor names in the passage: {mentioned}\n",
                   f"Actors associated with the same programme record: {associated}\n",
                   "These are distinct connection types. Neither establishes delivery or a participant's opinion about an actor.\n",
                   f"[Inspect the passage and draft](review.html#{e['passage_id']}).\n"]
            sections += ["<article><p>" + html.escape(eng) + "</p><details><summary>Read Spanish source and actor connections</summary><blockquote lang='es'>" + html.escape(e["text_es"]) +
                         "</blockquote><p class='meta'>" + html.escape(source) + "</p><p><strong>Names in the passage:</strong> " + html.escape(mentioned) +
                         "</p><p><strong>Same-record associations:</strong> " + html.escape(associated) + "</p><p class='meta'>Source voice: " + html.escape(str(e["source_voice"])) +
                         "; identity: " + html.escape(e["source_identity_status"]) + "</p></details><p><a href='review.html#" + e["passage_id"] + "'>Inspect and review</a></p></article>"]
    md += ["\n## Connections between barriers and possible responses\n",
           f"{len(query['response_barrier_candidates'])} draft comparison links share an explicit subject such as care or transport. "
           "They are saved in the query JSON. They do not establish a common episode, local applicability or implementation.\n",
           "\n## What remains unresolved\n",
           "Participant preferences, who would deliver a response, whether delivery occurred, how participation changed, "
           "and whether an intervention caused that change require additional evidence. "
           "This query does not estimate any of them.\n"]
    (output / "training_participation.md").write_text("\n".join(md), encoding="utf-8")
    page = """<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Training participation — first evidence query</title><style>body{font:18px/1.6 system-ui;color:#243440;background:#f4f6f8;margin:0}main{max-width:950px;margin:auto;padding:40px 24px 70px}h1{font-size:34px;line-height:1.25}h2{font-size:24px;margin-top:40px}h2 span{color:#617684}article{background:white;border:1px solid #d5e0e6;border-radius:8px;padding:22px;margin:16px 0}blockquote{white-space:pre-wrap;border-left:3px solid #819aa7;margin:18px 0;padding:0 17px}.notice{background:#fff2d5;padding:20px;border-left:4px solid #ad7400}.meta{font-size:14px;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:650}a{color:#135f78}</style></head><body><main>
<p><a href='review.html'>Open passage review</a></p><h1>What gets in the way of taking part in training?</h1>
<p>Reported barriers, proposed responses and reported actions from the evaluation sample, with their source passages and documented Mapping connections.</p>""" + "\n".join(sections) + "<h2>What still needs an answer?</h2><p>Who would deliver a response? Was it tried? Did participation change? The selected passages and automatic routing do not establish these answers.</p></main></body></html>"
    (output / "training_participation.html").write_text(page, encoding="utf-8")


def build(args):
    output = args.output.resolve()
    if output in {ROOT.resolve(), (ROOT / "analysis").resolve(), (ROOT / "analysis/embeddings").resolve()}:
        raise ValueError("Choose a separate evaluation output directory.")
    output.mkdir(parents=True, exist_ok=True)
    before = fingerprints(ROOT)
    passages = build_sample(ROOT, size=args.size)
    claims = [draft_claim(p) for p in passages]
    errors = [(c["claim_id"], validate_claim(c)) for c in claims if validate_claim(c)]
    if errors:
        raise ValueError(f"Invalid draft claims: {errors[:3]}")
    # Reject a stale experiment before overwriting any saved sample or query.
    if args.reuse_experiments:
        sample_hash = hashlib.sha256(json.dumps(passages, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        for path in (output / "benchmark/benchmark_results.json", output / "methods/method_comparison.json"):
            if not path.exists() or json.loads(path.read_text(encoding="utf-8")).get("sample_fingerprint") != sample_hash:
                raise ValueError(f"Cannot reuse experiments with a different sample: {path}")
    write_json(output / "run_status.json", {"status": "building", "source_fingerprints": before,
                                            "semantic_accuracy": None})
    integrity_output = output / "source_integrity"
    subprocess.run([sys.executable, str(ROOT / "merge_claims.py"), "--output-dir", str(integrity_output)], check=True)
    write_jsonl(output / "passages.jsonl", passages)
    write_jsonl(output / "claims_draft.jsonl", claims)
    with (output / "passage_review_index.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        fields = ["passage_id", "document_id", "leakage_group_id", "split", "source_kind", "source_record_key", "source_pdf", "source_page", "source_field", "gloss_en", "text_es"]
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(passages)
    graph = build_evidence_graph(ROOT, passages, claims)
    query = training_participation_query(passages, claims, graph)
    write_json(output / "evidence_graph.json", graph)
    write_json(output / "training_participation.json", query)
    write_query_report(query, output)
    from .benchmark import run_benchmarks
    from .methods import run_method_comparison
    if not args.reuse_experiments:
        run_benchmarks(ROOT, passages, output / "benchmark", models=() if args.skip_models else ("minilm",))
        run_method_comparison(ROOT, passages, output / "methods", hyperbase_limit=0 if args.skip_models else args.hyperbase_limit)
    write_review_html(passages, claims, query, output)
    after = fingerprints(ROOT)
    if before != after:
        raise RuntimeError("Production source inputs changed during evaluation; inspect before using this run.")
    status = {"status": "completed", "schema_version": "1.0", "sample_size": len(passages),
              "source_kinds": dict(Counter(p["source_kind"] for p in passages)),
              "splits": dict(Counter(p["split"] for p in passages)),
              "source_identity_status": dict(Counter(p["metadata"]["source_identity_status"] for p in passages)),
              "human_reviewed_claims": 0, "semantic_accuracy": None,
              "query_counts": query["counts"], "graph_nodes": len(graph["nodes"]), "graph_edges": len(graph["edges"]),
              "source_fingerprints": before, "production_sources_unchanged": True,
              "meaning": "Technical pipeline run with unreviewed draft labels; no semantic accuracy established."}
    write_json(output / "run_status.json", status)
    print(json.dumps({k: v for k, v in status.items() if k != "source_fingerprints"}, indent=2))
    print("Review:", output / "review.html")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "extract":
        from .extract import main as extract_main
        return extract_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("extract", help="Run local automatic proposition extraction (use extract --help for options).")
    run = commands.add_parser("build", help="Build the sample, draft frames, query and method diagnostics.")
    run.add_argument("--size", type=int, default=80)
    run.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    run.add_argument("--skip-models", action="store_true", help="Only deterministic technical diagnostics.")
    run.add_argument("--reuse-experiments", action="store_true", help="Reuse method outputs only when their full sample fingerprints match.")
    run.add_argument("--hyperbase-limit", type=int, default=8)
    review = commands.add_parser("import-review", help="Validate exported human decisions without promoting draft labels.")
    review.add_argument("reviews", type=Path)
    review.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if args.command == "build":
        build(args)
    else:
        rows = read_jsonl(args.reviews)
        errors = validate_reviews(rows, read_jsonl(args.output / "passages.jsonl"), read_jsonl(args.output / "claims_draft.jsonl"))
        if errors:
            parser.error("\n".join(errors))
        write_jsonl(args.output / "human_review_decisions.jsonl", rows)
        print(f"Validated {len(rows)} review decisions; draft frames unchanged and no automatic gold promotion.")


if __name__ == "__main__":
    main()
