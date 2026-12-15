#!/usr/bin/env python
"""Content fingerprints for cache keys — the app must never serve stale numbers.

Problem this fixes: the cached loaders keyed only on function identity, so
rebuilding any source CSV (merge_claims.py, seed_registry.py, ...) left the
app serving stale figures until the Streamlit process was restarted — while
the engine-room page displayed fresh file hashes right next to them.

Usage: every cached loader folds ``fingerprint(path)`` into its cache key.
A content change implies an mtime/size change, which re-computes the hash,
which changes the key, which invalidates the entry on the next rerun.

Fingerprints are 16-hex sha256 prefixes, memoised on (path, mtime_ns, size)
so an unchanged file is never re-hashed within a process.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def _sha_prefix(path_str: str, mtime_ns: int, size: int) -> str:
    # mtime_ns and size are the memo key; path_str is the payload.
    h = hashlib.sha256()
    with open(path_str, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def fingerprint(path: str | Path) -> str:
    """Stable 16-hex content stamp; ``"missing"`` when the file does not exist."""
    p = Path(path)
    try:
        stat = p.stat()
    except OSError:
        return "missing"
    return _sha_prefix(str(p), stat.st_mtime_ns, stat.st_size)


def fingerprint_all(paths) -> tuple[str, ...]:
    """Fingerprints of several files, in order — for multi-file cache keys."""
    return tuple(fingerprint(p) for p in paths)
