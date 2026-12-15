#!/usr/bin/env python
"""
Parameter registry — parameters as first-class, versioned objects.

Design doc: SYNTHETIC_DB_THEORY_AND_DESIGN.md §5.
Companion:  MODEL_ASSUMPTIONS.md (prose assumptions, migrated to rows here).

Principles enforced by this module:
  * a parameter is a ROW, never a constant in code
  * every row carries an epistemic status: calibrated | free | assumed
  * calibrated rows must cite their calibration_source (a real measured fact)
  * free rows must carry sweep ranges
  * guards (booleans that protect the honesty of the model) are checkable
    via assert_guards() — the engine calls this at startup, fail loudly
  * the registry is content-hashed; every run records the hash it used

Storage is CSV + JSON meta (project convention, git-diffable). SQLite is a
later option; the validation layer here is the schema-equivalent.

Run:  python registry.py            # validate current registry + print summary
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
REGISTRY_CSV = DATA_DIR / "parameter_registry.csv"
HISTORY_CSV = DATA_DIR / "parameter_history.csv"      # append-only audit trail
REGISTRY_META = DATA_DIR / "parameter_registry_meta.json"

REGISTRY_VERSION = 3

# ─── Schema ───────────────────────────────────────────────────────────────────

STATUSES = ("calibrated", "free", "assumed")
GROUPS = ("opinion_model", "causal_skeleton", "observation_process", "world_process")

REGISTRY_COLUMNS = [
    "parameter_id", "group", "description", "value", "unit", "status",
    "calibration_source", "range_low", "range_high", "distribution", "sweep",
    "assumption_ref", "rationale", "version", "superseded_by",
]


@dataclass
class Parameter:
    parameter_id: str
    group: str                       # opinion_model | causal_skeleton | observation_process | world_process
    description: str
    value: Any
    unit: str = ""
    status: str = "assumed"          # calibrated | free | assumed
    calibration_source: str = ""     # pointer to the measured fact (required if calibrated)
    range_low: float | None = None   # required if free
    range_high: float | None = None  # required if free
    distribution: str = "fixed"      # fixed | beta(a,b) | uniform | ...
    sweep: bool = False              # included in the designed ensemble
    assumption_ref: str = ""         # MODEL_ASSUMPTIONS A-## or design-doc section
    rationale: str = ""              # why this value (MODEL_ASSUMPTIONS prose lives here)
    version: int = REGISTRY_VERSION
    superseded_by: str = ""          # id@version of the replacement, once bumped


# ─── Guards ───────────────────────────────────────────────────────────────────
# Booleans that protect the honesty of the whole project. If any of these is
# flipped, downstream results are misleading by construction. The engine and
# the decision-output validator call assert_guards(); violations raise.

GUARDS: dict[str, Any] = {
    # A-05: K asymmetry is a prevalence artifact; directional C is not a discovery
    "k_directional_interpretation": False,
    # A-06: negatives break row-stochasticity -> interval invariance -> [-2,+2] scale
    "allow_negative_c_entries": False,
    # A-04: K is fixed from data; alpha is the only coupling knob. K is never estimated.
    "k_fixed_from_data": True,
    # A-10: records are evidence about people, not agents. Structural quarantine.
    "records_are_not_agents": True,
}


class GuardViolation(RuntimeError):
    pass


class RegistryIntegrityError(RuntimeError):
    """The registry CSV no longer matches its recorded content hash.

    Raised when parameter_registry.csv was modified outside a save()
    (hand-edit, interrupted adjudication, external tool). A registry whose
    history cannot be trusted is refused, not silently loaded with a stale
    meta. Re-stamp explicitly only after confirming the edit was intentional:
        python registry.py rehash --reason "..."
    """


# ─── Registry ─────────────────────────────────────────────────────────────────

@dataclass
class ParameterRegistry:
    version: int
    created_utc: str
    parameters: list[Parameter] = field(default_factory=list)

    # -- io -------------------------------------------------------------------

    @classmethod
    def load(cls, path: Path = REGISTRY_CSV, meta_path: Path = REGISTRY_META,
             verify_hash: bool = True) -> "ParameterRegistry":
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Run: python seed_registry.py"
            )
        with path.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        params = [_row_to_parameter(r) for r in rows]
        version = REGISTRY_VERSION
        created = ""
        stored_hash: str | None = None
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            version = meta.get("version", version)
            created = meta.get("created_utc", "")
            stored_hash = meta.get("hash")
        reg = cls(version=version, created_utc=created, parameters=params)
        if verify_hash and stored_hash:
            actual = reg.hash()
            if actual != stored_hash:
                raise RegistryIntegrityError(
                    f"{path.name} content hash {actual} does not match the recorded "
                    f"meta hash {stored_hash} — the CSV was modified outside a save() "
                    "(hand-edit, interrupted adjudication, or external tool). Refusing "
                    "to load a registry whose history cannot be trusted. If the edit "
                    "was intentional, re-stamp explicitly: "
                    "python registry.py rehash --reason \"...\""
                )
        return reg

    def save(self, path: Path = REGISTRY_CSV, meta_path: Path = REGISTRY_META) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=REGISTRY_COLUMNS)
            writer.writeheader()
            for p in self.parameters:
                writer.writerow({c: _fmt(getattr(p, c)) for c in REGISTRY_COLUMNS})
        meta_path.write_text(json.dumps({
            "version": self.version,
            "created_utc": self.created_utc,
            "n_parameters": len(self.parameters),
            "hash": self.hash(),
        }, indent=2), encoding="utf-8")

    # -- lookup ---------------------------------------------------------------

    def get(self, parameter_id: str) -> Parameter:
        for p in self.parameters:
            if p.parameter_id == parameter_id:
                return p
        raise KeyError(f"parameter_id '{parameter_id}' not in registry v{self.version}")

    def resolve(self) -> dict[str, Any]:
        """Flat {parameter_id: value} mapping the engine consumes."""
        return {p.parameter_id: p.value for p in self.parameters}

    def hash(self) -> str:
        """Content hash of the resolved parameter set. Runs pin THIS."""
        canonical = json.dumps(
            {p.parameter_id: p.value for p in sorted(self.parameters, key=lambda x: x.parameter_id)},
            sort_keys=True, ensure_ascii=False, default=str,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    # -- validation -----------------------------------------------------------

    def validate(self) -> list[str]:
        """Return a list of errors (empty = valid). Fail loudly, not silently."""
        errors: list[str] = []
        seen: set[str] = set()

        for p in self.parameters:
            pid = p.parameter_id

            if pid in seen:
                errors.append(f"{pid}: duplicate parameter_id")
            seen.add(pid)

            if p.status not in STATUSES:
                errors.append(f"{pid}: unknown status '{p.status}' (must be {STATUSES})")
            if p.group not in GROUPS:
                errors.append(f"{pid}: unknown group '{p.group}' (must be {GROUPS})")
            if not p.rationale:
                errors.append(f"{pid}: empty rationale (every parameter needs a why)")

            if p.status == "calibrated" and not p.calibration_source:
                errors.append(f"{pid}: calibrated but no calibration_source (point at a measured fact)")
            if p.status == "free" and (p.range_low is None or p.range_high is None):
                errors.append(f"{pid}: free but missing range_low/range_high")
            if p.range_low is not None and p.range_high is not None and p.range_low >= p.range_high:
                errors.append(f"{pid}: range_low >= range_high")
            if p.status == "free" and p.sweep is False:
                errors.append(f"{pid}: free but sweep=False (free parameters exist to be swept)")

            if pid in GUARDS:
                if p.status != "assumed":
                    errors.append(f"{pid}: guard must have status 'assumed' (it is a policy, not a measurement)")

        return errors

    def assert_guards(self) -> None:
        """Raise GuardViolation if any guard boolean has been flipped."""
        violations = []
        for gid, expected in GUARDS.items():
            actual = self.resolve().get(gid, None)
            if actual != expected:
                violations.append(f"{gid}: expected {expected!r}, registry has {actual!r}")
        if violations:
            raise GuardViolation(
                "GUARD VIOLATION — results would be misleading by construction:\n  "
                + "\n  ".join(violations)
            )

    # -- versioning -----------------------------------------------------------

    def bump(self, parameter_id: str, *, value: Any = None, rationale: str = "",
             status: str | None = None, reason: str = "") -> "ParameterRegistry":
        """
        Return a NEW registry at version+1 with parameter_id updated.
        Old row is appended to the audit trail (history CSV); superseded_by
        points at the replacement. The current CSV always holds one row per
        parameter (the latest version).
        """
        old = self.get(parameter_id)
        new_version = self.version + 1
        stamp = f"{parameter_id}@v{new_version}"

        new_params: list[Parameter] = []
        for p in self.parameters:
            if p.parameter_id != parameter_id:
                new_params.append(p)
                continue
            updated = Parameter(**{**asdict(p),
                                   "value": p.value if value is None else value,
                                   "status": status or p.status,
                                   "rationale": rationale or p.rationale,
                                   "version": new_version,
                                   "superseded_by": ""})
            new_params.append(updated)

        # audit trail: the superseded row, verbatim
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        superseded = {**asdict(old), "superseded_by": stamp, "_bump_reason": reason,
                      "_bumped_utc": _utcnow()}
        append_history(superseded)

        return ParameterRegistry(
            version=new_version,
            created_utc=_utcnow(),
            parameters=new_params,
        )

    def summary(self) -> str:
        by_status: dict[str, int] = {}
        by_group: dict[str, int] = {}
        for p in self.parameters:
            by_status[p.status] = by_status.get(p.status, 0) + 1
            by_group[p.group] = by_group.get(p.group, 0) + 1
        free_swept = sum(1 for p in self.parameters if p.status == "free" and p.sweep)
        return (
            f"parameter_registry v{self.version}  hash={self.hash()}  n={len(self.parameters)}\n"
            f"  by status: {by_status}\n"
            f"  by group : {by_group}\n"
            f"  free & swept (ensemble dimensions): {free_swept}"
        )


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt(v: Any) -> Any:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return v


def _coerce(value: Any) -> Any:
    """CSV round-trip: restore booleans, numbers, None; keep strings.

    Accepts both registry format ("true"/"false", written by _fmt) and
    pandas to_csv format ("True"/"False"), plus numpy scalars that a
    pd.read_csv round-trip produces — so hashes computed after a freeze
    match hashes computed before it.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value != value:  # NaN
        return None
    if not isinstance(value, str):
        try:  # numpy/python numeric scalar
            f = float(value)
            return int(f) if f.is_integer() else f
        except (TypeError, ValueError):
            return value
    s = value.strip()
    if s == "":
        return None
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        f = float(s)
        return int(f) if f.is_integer() and "." not in s and "e" not in low else f
    except ValueError:
        return s


def _row_to_parameter(row: dict[str, str]) -> Parameter:
    kwargs: dict[str, Any] = {}
    for f in fields(Parameter):
        if f.name not in row:
            continue
        raw = row[f.name]
        if f.name in ("range_low", "range_high"):
            kwargs[f.name] = float(raw) if raw not in ("", None) else None
        elif f.name == "version":
            kwargs[f.name] = int(raw) if raw else REGISTRY_VERSION
        elif f.name == "sweep":
            kwargs[f.name] = raw == "true"
        else:
            kwargs[f.name] = raw
    # numeric value restoration
    kwargs["value"] = _coerce(row.get("value", ""))
    return Parameter(**kwargs)


def append_history(row: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    exists = HISTORY_CSV.exists()
    cols = list(REGISTRY_COLUMNS) + ["_bump_reason", "_bumped_utc"]
    with HISTORY_CSV.open("a", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        writer.writerow({c: _fmt(row.get(c)) for c in cols})


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main() -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(description="Wind-tunnel parameter registry")
    sub = ap.add_subparsers(dest="cmd")
    rh = sub.add_parser("rehash", help="re-stamp the meta hash after an intentional CSV edit")
    rh.add_argument("--reason", required=True, help="why the CSV changed outside a save()")
    args = ap.parse_args()

    if args.cmd == "rehash":
        # Deliberate re-stamping: load without verification, record the change loudly.
        try:
            old_hash = ParameterRegistry.load().hash()
        except RegistryIntegrityError as e:
            old_hash = f"unreadable ({str(e).splitlines()[0][:60]}...)"
        reg = ParameterRegistry.load(verify_hash=False)
        reg.save()
        print(f"⚠ registry meta re-stamped  {old_hash} -> {reg.hash()}  (v{reg.version})")
        print(f"  reason: {args.reason}")
        print("  note: the CSV is now the source of truth; runs pinned to the old hash "
              "no longer correspond to this registry version")
        return

    try:
        reg = ParameterRegistry.load()
    except RegistryIntegrityError as e:
        print(f"✗ INTEGRITY FAILURE: {e}")
        raise SystemExit(3)
    errors = reg.validate()
    print(reg.summary())
    if errors:
        print(f"\nVALIDATION FAILED ({len(errors)}):")
        for e in errors:
            print(f"  ✗ {e}")
        raise SystemExit(1)
    print("  ✓ validation passed")
    try:
        reg.assert_guards()
        print("  ✓ guards intact")
    except GuardViolation as e:
        print(f"  ✗ {e}")
        raise SystemExit(2)


if __name__ == "__main__":
    main()
