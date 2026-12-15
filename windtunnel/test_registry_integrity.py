#!/usr/bin/env python
"""Integrity tests for the wind-tunnel trust core.

These protect the guarantees the project pitches to funders:
  1. the registry content hash always matches its recorded meta hash;
  2. a run's frozen parameters hash back to the value pinned at creation
     (the CSV type-round-trip must not silently brick result attachment);
  3. guards fail loudly (a flipped guard raises GuardViolation);
  4. integrity failures fail loudly (a hand-edited registry raises, not warns).

Run:      python windtunnel/test_registry_integrity.py
Also:     pytest windtunnel/test_registry_integrity.py   (plain functions, no fixtures needed)
Exit:     0 = all pass, 1 = at least one failure.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from registry import (  # noqa: E402
    GUARDS,
    GuardViolation,
    Parameter,
    ParameterRegistry,
    RegistryIntegrityError,
    _coerce,
)
from run_registry import RUNS_DIR, _param_hash  # noqa: E402


def _temp_registry_copy(tmp: Path) -> tuple[Path, Path]:
    """Copy the real registry + meta into tmp so tests never touch live data."""
    csv_src = HERE / "data" / "parameter_registry.csv"
    meta_src = HERE / "data" / "parameter_registry_meta.json"
    csv_dst, meta_dst = tmp / "parameter_registry.csv", tmp / "parameter_registry_meta.json"
    csv_dst.write_bytes(csv_src.read_bytes())
    meta_dst.write_bytes(meta_src.read_bytes())
    return csv_dst, meta_dst


def test_registry_hash_matches_meta() -> None:
    """The on-disk registry must hash to its recorded meta hash."""
    reg = ParameterRegistry.load()  # load() itself verifies; must not raise
    meta = json.loads((HERE / "data" / "parameter_registry_meta.json").read_text(encoding="utf-8"))
    assert reg.hash() == meta["hash"], (
        f"registry hash {reg.hash()} != meta hash {meta['hash']}"
    )


def test_frozen_runs_verify() -> None:
    """Every run's frozen parameters must hash back to its pinned registry_hash.

    This is the check that was silently broken by the CSV type round-trip:
    pandas read numeric values back as strings, so the recomputed hash could
    never match. Guarded here so it cannot regress.
    """
    checked = 0
    for run_dir in sorted(RUNS_DIR.iterdir()):
        frozen_path = run_dir / "parameters_used.csv"
        if not (run_dir.is_dir() and frozen_path.exists()):
            continue
        frozen = pd.read_csv(frozen_path, dtype=str, keep_default_na=False)
        meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
        h = _param_hash(frozen)
        assert h == meta["registry_hash"], (
            f"{run_dir.name}: frozen hash {h} != pinned {meta['registry_hash']}"
        )
        checked += 1
    assert checked >= 1, "no frozen runs found — test cannot exercise the round-trip"


def test_param_hash_roundtrip_types() -> None:
    """A typed registry must hash identically before and after a CSV freeze.

    Covers float / int / bool / None / string — the value types the registry
    actually holds. Simulates exactly what create_run() writes and what
    attach_results() reads back.
    """
    params = [
        Parameter("p_float", "world_process", "a float", 0.5, status="assumed", rationale="t"),
        Parameter("p_int", "world_process", "an int", 3, status="assumed", rationale="t"),
        Parameter("p_bool_t", "world_process", "a true bool", True, status="assumed", rationale="t"),
        Parameter("p_bool_f", "world_process", "a false bool", False, status="assumed", rationale="t"),
        Parameter("p_none", "world_process", "a none", None, status="assumed", rationale="t"),
        Parameter("p_str", "world_process", "a string", "abc", status="assumed", rationale="t"),
    ]
    reg = ParameterRegistry(version=99, created_utc="test", parameters=params)
    in_memory_hash = reg.hash()

    # freeze exactly as create_run does: _fmt then to_csv, then read back as str
    df = pd.DataFrame(params)
    from registry import _fmt
    df["value"] = df["value"].map(_fmt)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "frozen.csv"
        df.to_csv(p, index=False, encoding="utf-8-sig")
        frozen = pd.read_csv(p, dtype=str, keep_default_na=False)

    assert _param_hash(frozen) == in_memory_hash, (
        "frozen-then-rehashed value set does not match the in-memory registry hash"
    )


def test_coerce_case_insensitive_booleans() -> None:
    """_coerce must restore booleans from both registry and pandas CSV formats."""
    assert _coerce("true") is True
    assert _coerce("false") is False
    assert _coerce("True") is True
    assert _coerce("False") is False
    assert _coerce("") is None
    assert _coerce("0.5") == 0.5
    assert _coerce("3") == 3 and isinstance(_coerce("3"), int)
    assert _coerce("abc") == "abc"


def test_load_rejects_tampered_registry() -> None:
    """A hand-edited registry CSV must raise, not load silently with stale meta."""
    with tempfile.TemporaryDirectory() as td:
        csv_path, meta_path = _temp_registry_copy(Path(td))
        # tamper: change one value without touching meta
        text = csv_path.read_text(encoding="utf-8-sig")
        csv_path.write_text(text.replace("0.9492", "0.9999", 1), encoding="utf-8-sig")
        try:
            ParameterRegistry.load(path=csv_path, meta_path=meta_path)
        except RegistryIntegrityError:
            pass  # expected: fail loudly
        else:
            raise AssertionError("tampered registry loaded without RegistryIntegrityError")


def test_guards_fail_loudly() -> None:
    """A flipped guard boolean must raise GuardViolation, not pass silently."""
    reg = ParameterRegistry.load(verify_hash=False)
    flipped = None
    for p in reg.parameters:
        if p.parameter_id in GUARDS and p.value == GUARDS[p.parameter_id]:
            flipped = p
            break
    assert flipped is not None, "no guard parameter found to flip"
    flipped.value = not GUARDS[flipped.parameter_id]
    try:
        reg.assert_guards()
    except GuardViolation:
        pass  # expected: fail loudly
    else:
        raise AssertionError("flipped guard did not raise GuardViolation")
    flipped.value = GUARDS[flipped.parameter_id]  # restore (in-memory only)


def main() -> int:
    tests = [
        test_registry_hash_matches_meta,
        test_frozen_runs_verify,
        test_param_hash_roundtrip_types,
        test_coerce_case_insensitive_booleans,
        test_load_rejects_tampered_registry,
        test_guards_fail_loudly,
    ]
    failures = 0
    for t in tests:
        try:
            t()
            print(f"  ✓ {t.__name__}")
        except Exception as e:  # noqa: BLE001 — report, don't crash mid-suite
            failures += 1
            print(f"  ✗ {t.__name__}: {e}")
    print(f"\n{len(tests) - failures}/{len(tests)} integrity tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
