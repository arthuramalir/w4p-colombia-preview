#!/usr/bin/env python
"""
Run registry — every simulation run pins the exact registry version + hash it used.

Disk is the source of truth (lesson from RESUME.md). Each run gets:
  runs/<run_id>/meta.json            identity, pins, status, verdicts
  runs/<run_id>/parameters_used.csv  frozen copy of the resolved parameter set
  runs/<run_id>/design.csv           the designed experiment (one row per sim)
  runs/<run_id>/results.csv          one row per sim (engine fills this)

Rules:
  * a run is CREATED with status=planned and parameters frozen at creation
  * results may only be attached to a run whose parameters match (hash check)
  * sealing a run records its verdict classes — a run without verdicts cannot
    be sealed (pre-registered verdict discipline, design doc §3 L2)

Run:  python run_registry.py create --purpose "..." [--n-sims 512]
      python run_registry.py attach  run_0001 --design design.csv
      python run_registry.py seal    run_0001 --verdicts robust=3,contingent=5,artifact=2
      python run_registry.py list
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

from registry import ParameterRegistry, RegistryIntegrityError, _coerce, _fmt, _utcnow

HERE = Path(__file__).resolve().parent
RUNS_DIR = HERE / "runs"
RUN_INDEX = HERE / "data" / "run_registry.csv"

RUN_COLUMNS = ["run_id", "created_utc", "purpose", "n_sims", "registry_version",
               "registry_hash", "status", "sealed_utc", "verdicts", "notes"]
STATUSES = ("planned", "running", "completed", "sealed", "aborted")


class RunError(RuntimeError):
    pass


def _existing_run_ids() -> list[str]:
    if not RUNS_DIR.exists():
        return []
    return sorted(d.name for d in RUNS_DIR.iterdir() if d.is_dir() and d.name.startswith("run_"))


def _next_run_id() -> str:
    ids = _existing_run_ids()
    n = max((int(i.split("_")[1]) for i in ids), default=0) + 1
    return f"run_{n:04d}"


def _append_index(row: dict[str, Any]) -> None:
    RUN_INDEX.parent.mkdir(parents=True, exist_ok=True)
    exists = RUN_INDEX.exists()
    with RUN_INDEX.open("a", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_COLUMNS, extrasaction="ignore")
        if not exists:
            w.writeheader()
        w.writerow(row)


def _rewrite_index(rows: list[dict[str, Any]]) -> None:
    RUN_INDEX.parent.mkdir(parents=True, exist_ok=True)
    with RUN_INDEX.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_index() -> list[dict[str, Any]]:
    if not RUN_INDEX.exists():
        return []
    with RUN_INDEX.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# ─── Actions ──────────────────────────────────────────────────────────────────

def create_run(purpose: str, n_sims: int = 512, notes: str = "") -> str:
    """Freeze the current registry into a new run. Parameters cannot change after."""
    reg = ParameterRegistry.load()
    errors = reg.validate()
    if errors:
        raise RunError("registry invalid — fix before creating a run:\n  " + "\n  ".join(errors))
    reg.assert_guards()

    run_id = _next_run_id()
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True)

    # freeze: resolved params + full meta. Values are written in the registry's
    # own canonical CSV format (_fmt: lowercase booleans, empty for None) so
    # the frozen file round-trips to identical Python types on re-hash.
    params = pd.DataFrame(reg.parameters)
    params["value"] = params["value"].map(_fmt)
    params.to_csv(run_dir / "parameters_used.csv", index=False, encoding="utf-8-sig")
    meta = {
        "run_id": run_id,
        "created_utc": _utcnow(),
        "purpose": purpose,
        "n_sims": n_sims,
        "registry_version": reg.version,
        "registry_hash": reg.hash(),
        "status": "planned",
        "sealed_utc": None,
        "verdicts": None,
        "notes": notes,
    }
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    _append_index({k: ("" if v is None else v) for k, v in meta.items()})

    print(f"✓ {run_id} created  (registry v{reg.version} hash={reg.hash()}, n_sims={n_sims})")
    print(f"  freeze -> {run_dir}\\parameters_used.csv")
    print(f"  next: engine writes results.csv; then attach + seal")
    return run_id


def attach_design(run_id: str, design_path: Path) -> None:
    """Attach the designed experiment (one row per sim: sampled parameter values)."""
    run_dir = RUNS_DIR / run_id
    if not run_dir.exists():
        raise RunError(f"unknown run {run_id}")
    df = pd.read_csv(design_path)
    df.to_csv(run_dir / "design.csv", index=False, encoding="utf-8-sig")
    _update_meta(run_id, status="running")
    print(f"✓ {run_id}: design attached ({len(df)} sims) — status=running")


def attach_results(run_id: str, results_path: Path) -> None:
    """Attach results; verifies the run's frozen parameters still match their pinned hash.

    Two distinct checks, deliberately:
      1. Tamper check — the frozen parameters_used.csv still hashes to the
         registry_hash pinned in meta.json at creation (no silent drift between
         freeze and attach).
      2. Drift notice — the *live* registry may have moved on since this run was
         created. That is allowed (bumps are legitimate) but is surfaced, not
         hidden, so nobody mistakes a run against registry v1 for a run against v2.
    """
    run_dir = RUNS_DIR / run_id
    if not run_dir.exists():
        raise RunError(f"unknown run {run_id}")
    # dtype=str: pandas must not type-infer the frozen values. A numeric-looking
    # column would otherwise come back as float/int and hash differently from the
    # in-memory registry values it was frozen from.
    frozen = pd.read_csv(run_dir / "parameters_used.csv", dtype=str, keep_default_na=False)
    frozen_hash = _param_hash(frozen)
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    if frozen_hash != meta["registry_hash"]:
        raise RunError(
            f"frozen parameters of {run_id} (hash {frozen_hash}) do not match meta "
            f"({meta['registry_hash']}) — refusing to attach results to a drifted run"
        )
    # Drift notice: compare against the live registry, if it loads cleanly.
    try:
        live = ParameterRegistry.load()
        if (live.version, live.hash()) != (meta["registry_version"], meta["registry_hash"]):
            print(
                f"  ⚠ drift notice: {run_id} was frozen against registry "
                f"v{meta['registry_version']} ({meta['registry_hash']}); live registry is "
                f"v{live.version} ({live.hash()}). Attaching anyway — the frozen copy is "
                "authoritative for this run — but do not compare results across versions "
                "without re-running."
            )
    except (RegistryIntegrityError, FileNotFoundError):
        print(f"  ⚠ live registry unavailable or unverified; {run_id} frozen-copy check "
              "still passed (meta hash verified)")
    df = pd.read_csv(results_path)
    df.to_csv(run_dir / "results.csv", index=False, encoding="utf-8-sig")
    _update_meta(run_id, status="completed")
    print(f"✓ {run_id}: results attached ({len(df)} rows, hash verified) — status=completed")


def seal_run(run_id: str, verdicts: str) -> None:
    """Seal with pre-registered verdict counts, e.g. robust=3,contingent=5,artifact=2."""
    run_dir = RUNS_DIR / run_id
    if not (run_dir / "results.csv").exists():
        raise RunError(f"{run_id} has no results.csv — seal only after attach")
    parsed: dict[str, int] = {}
    for part in verdicts.split(","):
        k, _, v = part.partition("=")
        parsed[k.strip()] = int(v)
    _update_meta(run_id, status="sealed", verdicts=json.dumps(parsed), sealed_utc=_utcnow())
    print(f"✓ {run_id} sealed with verdicts {parsed}")


def _update_meta(run_id: str, **updates: Any) -> None:
    run_dir = RUNS_DIR / run_id
    meta_path = run_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.update(updates)
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = load_index()
    for r in rows:
        if r["run_id"] == run_id:
            for k, v in updates.items():
                r[k] = "" if v is None else v
    _rewrite_index(rows)


def _param_hash(frozen_df: "pd.DataFrame") -> str:
    """Hash a frozen parameter table.

    Values are restored to their registry Python types via registry._coerce
    (the same function registry.load() uses) before hashing. Without this, a
    frozen CSV round-trips numbers as strings ("0.5") while the live registry
    holds floats (0.5), and json.dumps encodes them differently — the hash check
    could then never pass, silently bricking result attachment for every run.
    """
    resolved = {r["parameter_id"]: _coerce(r["value"]) for _, r in frozen_df.iterrows()}
    canonical = json.dumps(resolved, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def list_runs() -> None:
    rows = load_index()
    if not rows:
        print("no runs yet — create one: python run_registry.py create --purpose '...'")
        return
    print(f"{'run_id':<10} {'created':<21} {'ver':>3} {'hash':<17} {'status':<10} purpose")
    for r in rows:
        print(f"{r['run_id']:<10} {r['created_utc']:<21} {r['registry_version']:>3} "
              f"{r['registry_hash']:<17} {r['status']:<10} {r['purpose'][:50]}")


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description="Wind-tunnel run registry")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create", help="create a run, freezing the current registry")
    c.add_argument("--purpose", required=True)
    c.add_argument("--n-sims", type=int, default=512)
    c.add_argument("--notes", default="")

    d = sub.add_parser("attach", help="attach design or results to a run")
    d.add_argument("run_id")
    d.add_argument("--design", type=Path)
    d.add_argument("--results", type=Path)

    s = sub.add_parser("seal", help="seal a completed run with verdict counts")
    s.add_argument("run_id")
    s.add_argument("--verdicts", required=True, help="e.g. robust=3,contingent=5,artifact=2")

    sub.add_parser("list", help="list all runs")

    args = ap.parse_args()
    if args.cmd == "create":
        create_run(args.purpose, args.n_sims, args.notes)
    elif args.cmd == "attach":
        if args.design:
            attach_design(args.run_id, args.design)
        if args.results:
            attach_results(args.run_id, args.results)
        if not args.design and not args.results:
            raise SystemExit("attach: give --design or --results")
    elif args.cmd == "seal":
        seal_run(args.run_id, args.verdicts)
    elif args.cmd == "list":
        list_runs()


if __name__ == "__main__":
    main()
