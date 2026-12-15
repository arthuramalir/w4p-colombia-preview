#!/usr/bin/env python
"""Runs — history, frozen-parameter drift check."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from wt_loaders import HERE, load_registry_status, load_runs

st.title(":material/science: Wind-tunnel runs")
st.caption("Every run freezes the exact registry hash it used. Results attach only to "
           "hash-matched runs. Sealing requires pre-declared verdict counts.")

runs = load_runs()
status = load_registry_status()

if not runs:
    st.info("No runs yet. Create one from the CLI:\n\n"
            "`python run_registry.py create --purpose '...' --n-sims 512`")
else:
    rows = []
    for r in runs:
        run_dir = HERE / "runs" / r["run_id"]
        meta_p = run_dir / "meta.json"
        meta_r = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        rows.append({**r,
                     "results": (run_dir / "results.csv").exists(),
                     "design": (run_dir / "design.csv").exists(),
                     "verdicts": meta_r.get("verdicts")})
    rdf = pd.DataFrame(rows)
    st.dataframe(
        rdf[["run_id", "created_utc", "registry_version", "registry_hash",
             "n_sims", "status", "purpose", "verdicts"]],
        width="stretch", hide_index=True)

    st.markdown("#### Frozen parameter drift")
    reg_hash = status["hash"]
    for r in runs:
        if r["status"] in ("planned", "running"):
            if r["registry_hash"] != reg_hash:
                st.warning(
                    f"{r['run_id']} froze registry hash {r['registry_hash']} — current "
                    f"registry is {reg_hash}. Parameters changed since creation; results "
                    f"must be interpreted against the FROZEN set.",
                    icon=":material/warning:")
            else:
                st.success(f"{r['run_id']} matches current registry ({reg_hash})",
                           icon=":material/check_circle:")

st.markdown("#### CLI")
st.code(
    "python run_registry.py create  --purpose '...' --n-sims 512\n"
    "python run_registry.py attach  run_0001 --design design.csv\n"
    "python run_registry.py attach  run_0001 --results results.csv\n"
    "python run_registry.py seal    run_0001 --verdicts robust=3,contingent=5,artifact=2",
    language="powershell")
