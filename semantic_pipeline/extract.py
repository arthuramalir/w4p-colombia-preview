"""Run local automatic extraction in isolated, resumable experiment folders."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import uuid
from importlib import metadata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .extraction import OllamaProvider, extract_passage, lexical_baseline, prompt_hash
from .extraction_schema import make_result, validate_extraction

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SAMPLE = ROOT / "analysis/semantic_evaluation/passages.jsonl"
DEFAULT_OUTPUT = ROOT / "analysis/semantic_evaluation/automatic"


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def dump(path, value):
    # OneDrive/browser readers can briefly hold Windows destination handles.
    # Unique staging files preserve atomic writes without sharing a temp name.
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for attempt in range(8):
            try:
                temp.replace(path)
                return
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(min(.1 * (2 ** attempt), 1.0))
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def append(path, value):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "unavailable"


def code_hashes():
    names = ["extract.py", "extraction.py", "extraction_schema.py", "proposition.schema.json", "hyperbase_converter.py", "schema.py", "methods.py"]
    return {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in names if (Path(__file__).parent / name).exists()}


def safe_output(path):
    path = Path(path).resolve()
    # Only the isolated automatic experiment tree is writable by this runner.
    if not path.is_relative_to(DEFAULT_OUTPUT.resolve()):
        raise ValueError(f"Output must stay within isolated experiment root {DEFAULT_OUTPUT}")
    return path


def _run(args, provider=None, tracker=None):
    sample = read_jsonl(args.sample)
    if args.limit:
        sample = sample[:args.limit]
    if len({p['passage_id'] for p in sample}) != len(sample):
        raise ValueError("Duplicate input passage IDs")
    provider = provider or OllamaProvider(args.model, args.base_url, timeout=args.timeout, num_predict=args.num_predict)
    provider_meta = provider.describe()
    saved_path = ROOT / "analysis/semantic_evaluation/methods/hyperbase_parses.jsonl"
    contract = {"sample_sha256": _hash(sample), "provider": provider_meta, "code_hashes": code_hashes(),
                "saved_hyperbase_sha256": hashlib.sha256(saved_path.read_bytes()).hexdigest() if saved_path.exists() else None,
                "runtime_versions": {name: _version(name) for name in ["hyperbase", "hyperbase-parser-ab", "spacy", "es_core_news_sm"]},
                "prompt_sha256": prompt_hash(), "hyperbase_mode": "parse_all" if args.parse_all_hyperbase else "saved_only"}
    root = safe_output(args.output_root)
    root.mkdir(parents=True, exist_ok=True)
    if args.resume:
        if not re.fullmatch(r"run_\d{8}T\d{6}_\d{6}Z", args.resume):
            raise ValueError("Resume accepts a generated run directory name, not a path")
        output = (root / args.resume).resolve()
        if output.parent != root:
            raise ValueError("Resume path escapes the isolated output root")
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("contract") != contract:
            raise ValueError("Cannot resume: sample, model, settings, prompt or code changed")
    else:
        run_id = datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%S_%fZ")
        output = root / run_id
        output.mkdir()
        manifest = {"run_id": run_id, "status": "running", "started_utc": datetime.now(timezone.utc).isoformat(),
                    "contract": contract, "sample_size": len(sample), "progress": 0,
                    "methods": ["lexical", "llm", "hyperbase"],
                    "semantic_accuracy": None, "working_status": "automatic_unreviewed_drafts",
                    "assessment_scope": "Development/exploratory run, including prior held-out examples; no independent performance estimate"}
        if tracker is not None:
            tracker.update(output=output, manifest=manifest)
        dump(output / "manifest.json", manifest)
        (output / "passages.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in sample), encoding="utf-8")
    if tracker is not None:
        tracker.update(output=output, manifest=manifest)
    print("Run:", output, flush=True)
    saved = {p["passage_id"]: p for p in read_jsonl(saved_path)} if saved_path.exists() else {}
    parser = None
    parser_error = None
    if args.parse_all_hyperbase:
        try:
            from .benchmark import offline_models
            with offline_models():
                from hyperbase import get_parser
                parser = get_parser("alphabeta", lang="es")
        except Exception as error:
            parser_error = str(error)
    completed = {}
    for method in manifest["methods"]:
        path = output / (method + ".jsonl")
        completed[method] = {r["passage_id"]: r for r in read_jsonl(path)} if path.exists() else {}
    for number, passage in enumerate(sample, 1):
        pid = passage["passage_id"]
        if pid not in completed["lexical"]:
            result = lexical_baseline(passage)
            append(output / "lexical.jsonl", result)
            completed["lexical"][pid] = result
        if pid not in completed["hyperbase"]:
            from .hyperbase_converter import convert_hyperbase
            parsed = saved.get(pid)
            if args.parse_all_hyperbase and parser:
                try:
                    from .benchmark import offline_models
                    from .methods import align_extraction
                    with offline_models():
                        parses = [r.to_dict() for r in parser.parse(passage["text_es"])]
                    for item in parses:
                        item["source_alignment"] = align_extraction(item.get("text", ""), passage["text_es"])
                    parsed = {"passage_id": pid, "text_es": passage["text_es"], "parses": parses}
                    append(output / "hyperbase_raw.jsonl", parsed)
                except Exception as error:
                    parsed = {"passage_id": pid, "parses": [], "error": str(error)}
            if parsed:
                result = convert_hyperbase(passage, parsed)
            else:
                result = make_result(passage, "hyperbase_converter", "unavailable" if parser_error else "not_run")
                result["errors"] = [parser_error or "No saved parser output for this passage"]
            errors = validate_extraction(result, passage)
            if errors:
                result = make_result(passage, "hyperbase_converter", "failed")
                result["errors"] = errors
            append(output / "hyperbase.jsonl", result)
            completed["hyperbase"][pid] = result
        manifest["converter_progress"] = number
        manifest["counts"] = {method: dict(Counter(r["status"] for r in results.values())) for method, results in completed.items()}
        dump(output / "manifest.json", manifest)
        print(f"converter {number}/{len(sample)}", flush=True)
    for number, passage in enumerate(sample, 1):
        pid = passage["passage_id"]
        if pid not in completed["llm"]:
            result = extract_passage(passage, provider)
            append(output / "llm.jsonl", result)
            completed["llm"][pid] = result
        manifest["progress"] = number
        manifest["updated_utc"] = datetime.now(timezone.utc).isoformat()
        manifest["counts"] = {method: dict(Counter(r["status"] for r in results.values())) for method, results in completed.items()}
        dump(output / "manifest.json", manifest)
        llm = completed["llm"][pid]
        print(f"{number}/{len(sample)} {pid[:22]} llm={llm['status']} propositions={len(llm['propositions'])}", flush=True)
    manifest["status"] = "completed_with_failures" if any(r["status"] == "failed" for rows in completed.values() for r in rows.values()) else "completed"
    manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["proposition_counts"] = {method: sum(len(r["propositions"]) for r in rows.values()) for method, rows in completed.items()}
    dump(output / "manifest.json", manifest)
    dump(root / "latest.json", {"run_id": manifest["run_id"], "status": manifest["status"], "contract_sha256": _hash(contract)})
    print(json.dumps({k: manifest[k] for k in ["run_id", "status", "counts", "proposition_counts"]}, indent=2), flush=True)
    return output


def run(args, provider=None):
    tracker = {}
    try:
        return _run(args, provider, tracker)
    except BaseException as error:
        # Preserve interruption/failure even if no latest pointer can be written.
        # Never replace an earlier successfully completed latest run on failure.
        if tracker.get("output") and tracker.get("manifest"):
            manifest = tracker["manifest"]
            manifest.update(status="interrupted" if isinstance(error, KeyboardInterrupt) else "failed",
                            execution_error=f"{type(error).__name__}: {error}",
                            finished_utc=datetime.now(timezone.utc).isoformat())
            try:
                dump(tracker["output"] / "manifest.json", manifest)
            except Exception:
                pass
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--model", default="qwen3:8b")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--num-predict", type=int, default=900)
    parser.add_argument("--parse-all-hyperbase", action="store_true")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    run(args)


if __name__ == "__main__":
    main()
