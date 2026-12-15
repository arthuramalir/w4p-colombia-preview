"""Source-aligned extraction experiments, with explicit unreviewed status.

The lexical claim baseline and Hyperbase have different outputs. This runner
keeps them side by side for review instead of calling a successful parse an
accurate domain interpretation. It never calls cloud services.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import time
from importlib import metadata
from pathlib import Path

from semantic_pipeline.benchmark import offline_models


def align_extraction(text: str, source: str) -> dict:
    """Locate an extraction in its supplied source only, retaining ambiguity."""
    if not text:
        return {"status": "empty", "start": None, "end": None, "candidates": []}
    starts = [match.start() for match in re.finditer(re.escape(text), source)]
    if starts:
        candidates = [{"start": start, "end": start + len(text)} for start in starts]
        return {"status": "exact" if len(starts) == 1 else "ambiguous_exact", **candidates[0], "candidates": candidates}
    # Build a map so whitespace-normalized locations still refer to raw source.
    chars, offsets, ends = [], [], []
    for match in re.finditer(r"\S+", source):
        if chars:
            chars.append(" ")
            offsets.append(match.start())
            ends.append(match.start())
        for position in range(match.start(), match.end()):
            chars.append(source[position])
            offsets.append(position)
            ends.append(position + 1)
    normalized = "".join(chars)
    needle = re.sub(r"\s+", " ", text).strip()
    matches = list(re.finditer(re.escape(needle), normalized)) if needle else []
    candidates = [{"start": offsets[m.start()], "end": ends[m.end() - 1]} for m in matches]
    if not candidates:
        return {"status": "unmatched", "start": None, "end": None, "candidates": []}
    return {"status": "normalized" if len(candidates) == 1 else "ambiguous_normalized", **candidates[0], "candidates": candidates}


def validate_extraction(passage: dict, claim: dict) -> list[str]:
    """Validate domain schema and identity; source location is not semantic truth."""
    from semantic_pipeline.schema import validate_claim

    errors = validate_claim(claim)
    for key in ("passage_id", "document_id"):
        if passage.get(key) != claim.get(key):
            errors.append(f"{key}: does not match supplied source passage")
    alignment = align_extraction(claim.get("text_es", ""), passage["text_es"])
    if alignment["status"] not in {"exact", "normalized"}:
        errors.append(f"source alignment: {alignment['status']}")
    if "source_text" in passage:
        span = claim.get("evidence", {}).get("span", {})
        start, end = span.get("start", -1), span.get("end", -1)
        if not isinstance(start, int) or not isinstance(end, int) or not (0 <= start < end <= len(passage["source_text"])):
            errors.append("source span: outside declared source text")
        elif passage["source_text"][start:end] != claim.get("text_es"):
            errors.append("source span: extracted text differs from declared source slice")
    review = claim.get("review", {})
    if review.get("is_gold") and (review.get("status") not in {"reviewed", "adjudicated"} or not review.get("reviewer")):
        errors.append("Gold requires independent reviewed status and named reviewer")
    return errors


def _version(name: str):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _choose_hyperbase_sample(sample: list[dict], limit: int) -> list[dict]:
    # Pilot IDs and difficult examples are development material only. Held-out
    # examples remain untouched by method debugging and pattern adjustment.
    development = [r for r in sample if r["split"] not in {"test", "heldout", "held_out"}]
    selected = []
    for kind in ("listening_account", "document"):
        matches = [r for r in development if r["source_kind"] == kind]
        if matches:
            selected.append(matches[0])
    for row in sorted(development, key=lambda r: (not any(x in str(r.get("selection_reasons", [])) for x in ("pilot", "negat", "difficult", "proposal")), r["passage_id"])):
        if row not in selected:
            selected.append(row)
        if len(selected) >= limit:
            break
    return selected[:limit]


def hyperbase_experiment(sample: list[dict], limit: int = 8) -> tuple[dict, list[dict]]:
    """Attempt the installed Spanish parser with cached weights and no network."""
    status = {"status": "unavailable", "version": _version("hyperbase"),
              "plugin_version": _version("hyperbase-parser-ab"), "language": "es",
              "network": "offline", "assessment": "structural_diagnostic_only",
              "semantic_accuracy": None, "domain_frame_mapping": "not_implemented_pending_review"}
    if limit <= 0:
        status.update({"status": "not_run_disabled", "reason": "Hyperbase experiment explicitly disabled by limit=0."})
        return status, []
    if not status["version"]:
        status["reason"] = "hyperbase is not installed"
        return status, []
    try:
        with offline_models():
            from hyperbase import get_parser
            from hyperbase.parsers import list_parsers
            plugins = list_parsers()
            status["installed_plugins"] = sorted(plugins)
            if "alphabeta" not in plugins:
                status["reason"] = "No open AlphaBeta parser plugin installed"
                return status, []
            import torch
            torch.set_num_threads(min(4, max(1, torch.get_num_threads())))
            t0 = time.monotonic()
            parser = get_parser("alphabeta", lang="es")
            status["load_seconds"] = round(time.monotonic() - t0, 3)
            status["spacy_model"] = getattr(getattr(parser, "nlp", None), "meta", {}).get("name")
            chosen = _choose_hyperbase_sample(sample, limit)
            results = []
            for passage in chosen:
                t0 = time.monotonic()
                parses = []
                try:
                    for result in parser.parse(passage["text_es"]):
                        record = result.to_dict()
                        record["source_alignment"] = align_extraction(record.get("text", ""), passage["text_es"])
                        # Raw syntax is retained; no named actor, causal truth or
                        # target-relative stance is inferred from parser success.
                        parses.append(record)
                    results.append({"passage_id": passage["passage_id"], "document_id": passage["document_id"],
                                    "split": passage["split"], "text_es": passage["text_es"],
                                    "gloss_en": passage.get("gloss_en"), "parses": parses,
                                    "elapsed_seconds": round(time.monotonic() - t0, 3),
                                    "review_status": "unreviewed_draft", "is_gold": False})
                except Exception as error:
                    results.append({"passage_id": passage["passage_id"], "document_id": passage["document_id"],
                                    "split": passage["split"], "text_es": passage["text_es"], "parses": parses,
                                    "error": f"{type(error).__name__}: {error}",
                                    "review_status": "unreviewed_draft", "is_gold": False})
            all_parses = [p for row in results for p in row["parses"]]
            status.update({"status": "completed_local_experiment", "passages_attempted": len(chosen),
                           "passages_with_exception": sum("error" in row for row in results),
                           "sentence_parses": len(all_parses), "parser_flagged_failures": sum(bool(p.get("failed")) for p in all_parses),
                           "source_aligned_sentence_parses": sum(p["source_alignment"]["status"] in {"exact", "normalized"} for p in all_parses),
                           "review_status": "unreviewed_draft"})
            return status, results
    except Exception as error:
        status.update({"status": "unavailable_or_failed", "reason": f"{type(error).__name__}: {error}", "download_attempted": False})
        return status, []


def run_method_comparison(root: Path, sample: list[dict], output: Path, hyperbase_limit: int = 8) -> dict:
    from semantic_pipeline.schema import draft_claim

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    drafts, checks = [], []
    for passage in sample:
        claim = draft_claim(passage)
        errors = validate_extraction(passage, claim)
        checks.append({"passage_id": passage["passage_id"], "schema_and_identity_errors": errors,
                       "source_alignment": align_extraction(claim["text_es"], passage["text_es"]),
                       "semantic_validity": "unreviewed"})
        drafts.append(claim)
    baseline = {"status": "completed_deterministic_draft", "passages": len(drafts),
                "schema_or_identity_failures": sum(bool(row["schema_and_identity_errors"]) for row in checks),
                "source_identity_unresolved": sum(r.get("metadata", {}).get("source_identity_status") not in {"resolved", "record_field_identified"} for r in sample),
                "semantic_accuracy": None,
                "limitations": "Lexical facet cues and copied legacy labels; unknown attribution and relations abstain. Machine labels are not gold."}
    hyperbase, parses = hyperbase_experiment(sample, hyperbase_limit)
    langextract = {"installed_version": _version("langextract"), "status": "not_run_no_local_model_configured",
                   "reason": "No local LangExtract provider/model was configured. No cloud requests or credentials used.",
                   "semantic_accuracy": None}
    if not langextract["installed_version"]:
        langextract["status"] = "unavailable_not_installed"
    report = {"scope": "small_local_method_experiment",
        "sample_fingerprint": hashlib.sha256(json.dumps(sample, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
        "methods": {
        "lexical_claim_baseline": baseline, "hyperbase_alphabeta": hyperbase, "langextract": langextract},
        "accuracy_comparison": {"status": "not_computed_no_reviewed_gold", "reason": "Schema validity, quote matching and a successful hypergraph parse do not establish a correct interpretation."},
        "review_questions": ["Who is reporting, and whom is the statement about?", "Are negation and its scope retained?",
                             "Is the response proposed or performed?", "Are conditions, time and unspecified actors retained?",
                             "Does any relation add information unsupported by the passage?"]}
    for filename, rows in (("draft_claims.jsonl", drafts), ("extraction_checks.jsonl", checks), ("hyperbase_parses.jsonl", parses)):
        (output / filename).write_text("".join(json.dumps(row, ensure_ascii=False, default=str) + "\n" for row in rows), encoding="utf-8")
    (output / "method_comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Structured extraction comparison", "", "All interpretations are drafts. No accuracy score has been computed from these outputs.", "",
             "| Method | Actual execution | Interpretation |", "|---|---|---|"]
    for name, details in report["methods"].items():
        description = details.get("reason") or details.get("limitations") or "Raw Spanish semantic hypergraphs retained for bilingual review; no domain-frame conversion asserted."
        lines.append(f"| {name} | {details['status']} | {description.replace('|', '/')} |")
    lines.extend(["", "## Actual run", "",
                  f"- Deterministic draft frames: {baseline['passages']}; schema or declared-source failures: {baseline['schema_or_identity_failures']}.",
                  f"- Unresolved source identities retained as difficult examples: {baseline['source_identity_unresolved']}; these are not promoted to verified evidence.",
                  f"- Hyperbase passages attempted: {hyperbase.get('passages_attempted', 0)}; sentence parses: {hyperbase.get('sentence_parses', 0)}; parser-flagged failures: {hyperbase.get('parser_flagged_failures', 'not run')}.",
                  f"- Hyperbase sentence parses aligned to their source passages: {hyperbase.get('source_aligned_sentence_parses', 0)}.",
                  "- Independently reviewed semantic accuracy: not computed."])
    lines.extend(["", "The deterministic baseline emits schema-valid candidate facets linked to cue spans. It preserves unknowns; it does not identify a speaker or infer social relationships from topic overlap.",
                  "", "Hyperbase, when available, is tested on development passages only. Its raw edge, tokens, parser failure flags and source alignment are saved in hyperbase_parses.jsonl. A successful parse is a structural result, not proof of semantic accuracy.",
                  "", "LangExtract can be evaluated later with an explicitly configured local provider. An absent package or unconfigured provider remains an honest not-run result.",
                  "", "## Questions for independent bilingual review", ""])
    lines.extend(f"- {question}" for question in report["review_questions"])
    (output / "method_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--hyperbase-limit", type=int, default=8)
    args = parser.parse_args()
    sample = [json.loads(line) for line in args.sample.read_text(encoding="utf-8").splitlines() if line.strip()]
    result = run_method_comparison(Path.cwd(), sample, args.output_dir, args.hyperbase_limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
