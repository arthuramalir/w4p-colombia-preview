"""Content identities and source-constrained quotation verification.

Document identity denotes PDF bytes, not the number of attachments or records
that happen to reference them. A matched quote verifies textual support only.
It does not validate its interpretation or the truth of the reported event.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

WS = re.compile(r"\s+")


def stable_id(kind: str, *parts) -> str:
    payload = json.dumps(parts, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return f"{kind}_{hashlib.sha256(payload).hexdigest()}"


def document_id_for_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return f"doc_{digest.hexdigest()}"


def norm_with_map(text: str) -> tuple[str, list[int]]:
    """Collapse whitespace while retaining each output character's raw index."""
    out, positions = [], []
    pending = False
    for i, char in enumerate(text):
        if char.isspace():
            pending = True
            continue
        if pending and out:
            out.append(" ")
            positions.append(i)
        pending = False
        out.append(char)
        positions.append(i)
    return "".join(out), positions


def unique_rows(rows: list[dict]) -> list[dict]:
    """Remove identical association rows, preserving all genuinely different links."""
    seen, result = set(), []
    for row in rows:
        key = json.dumps(row, sort_keys=True, ensure_ascii=False)
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result


def find_spans(quote: str, text: str) -> list[dict]:
    """Return every supporting span; repeated spans must not select the first."""
    if not quote:
        return []
    matches = []
    start = 0
    while (offset := text.find(quote, start)) >= 0:
        matches.append({"start": offset, "end": offset + len(quote),
                        "match_kind": "exact"})
        start = offset + 1
    if matches:
        return matches
    normal_quote = WS.sub(" ", quote).strip()
    if len(normal_quote) < 8:
        return []
    normal_text, positions = norm_with_map(text)
    start = 0
    while (offset := normal_text.find(normal_quote, start)) >= 0:
        end = offset + len(normal_quote) - 1
        matches.append({"start": positions[offset], "end": positions[end] + 1,
                        "match_kind": "normalised"})
        start = offset + 1
    return matches


class SourceIndex:
    """Resolve quotes only inside the declared source or extraction batch.

    Batch splits inherit the recorded parent batch's allowed sources. If that
    leaves multiple byte-distinct documents, the result remains ambiguous.
    Byte-identical copies are one document with multiple attachment links.
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self.pages: dict[tuple[str, int], str] = {}
        self.stem_to_pdf: dict[str, str] = {}
        self.documents: dict[str, dict] = {}
        self.pdf_to_document: dict[str, str] = {}
        self.pdf_records: dict[str, list[dict]] = defaultdict(list)
        self.batches: dict[str, list[str]] = {}
        for row in self._csv("analysis/pdf_page_manifest.csv"):
            self.stem_to_pdf[row["pdf_stem"]] = row["pdf"]
        for directory in sorted((self.root / "pdf_text").iterdir()):
            if not directory.is_dir():
                continue
            for path in directory.glob("page_*.txt"):
                try:
                    page = int(path.stem.split("_")[1])
                except (ValueError, IndexError):
                    continue
                self.pages[(directory.name, page)] = path.read_text(encoding="utf-8")
                self.stem_to_pdf.setdefault(directory.name, f"{directory.name}.pdf")
        links = self._csv("analysis/pdf_record_links.csv")
        self.input_link_rows = len(links)
        self.unique_link_rows = len(unique_rows(links))
        for row in unique_rows(links):
            self.pdf_records[row["pdf_filename"]].append(row)
        for pdf in sorted(set(self.stem_to_pdf.values())):
            path = self.root / "attachments" / pdf
            if not path.exists():
                continue
            document_id = document_id_for_file(path)
            self.pdf_to_document[pdf] = document_id
            document = self.documents.setdefault(document_id, {
                "document_id": document_id, "identity_basis": "sha256_pdf_bytes",
                "filenames": [], "attachments": [],
            })
            document["filenames"].append(pdf)
            for row in self.pdf_records.get(pdf, []):
                attachment = {k: row.get(k, "") for k in
                              ("attachment_id", "attachment_field", "endpoint",
                               "record_id", "record_name", "pdf_filename")}
                attachment["attachment_uid"] = stable_id(
                    "att", "w4p", row.get("attachment_id") or pdf)
                document["attachments"].append(attachment)
        batch_dir = self.root / "analysis/llm_extraction"
        files = [batch_dir / "batches.json", *sorted(batch_dir.glob("*splits.json"))]
        for path in files:
            if not path.exists():
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            for batch in payload.get("batches", []) if isinstance(payload, dict) else payload:
                self.batches[batch["batch_id"]] = batch.get("pdfs") or [
                    self.stem_to_pdf.get(stem, f"{stem}.pdf")
                    for stem in batch.get("stems", [])]

    def _csv(self, relative: str) -> list[dict]:
        with (self.root / relative).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def allowed_sources(self, batch_id: str) -> list[str]:
        if batch_id in self.batches:
            return self.batches[batch_id]
        # Recorded child names include batch_03_p00-11 and batch_15a/b/c.
        match = re.fullmatch(r"(batch_\d+)(?:[a-z]|_p\d+-\d+)", batch_id)
        return self.batches.get(match.group(1), []) if match else []

    def resolve(self, quote: str, page: int | None, batch_id: str,
                source_pdf: str | None = None) -> dict:
        allowed = self.allowed_sources(batch_id)
        # An explicit source must also respect a known batch constraint.
        if source_pdf:
            source_pdf = Path(source_pdf).name
            if allowed and source_pdf not in allowed:
                return {"status": "declared_source_outside_batch", "candidates": [],
                        "allowed_sources": allowed}
            allowed = [source_pdf]
        if not allowed:
            return {"status": "missing_source_scope", "candidates": [],
                    "allowed_sources": []}
        try:
            page = int(page)
        except (TypeError, ValueError):
            return {"status": "invalid_page", "candidates": [],
                    "allowed_sources": allowed}
        candidates = []
        for pdf in sorted(set(allowed)):
            document_id = self.pdf_to_document.get(pdf)
            if not document_id:
                continue
            text = self.pages.get((Path(pdf).stem, page), "")
            for span in find_spans(quote, text):
                candidates.append({"source_pdf": pdf, "document_id": document_id,
                                   "source_page": page, **span})
        ids = {candidate["document_id"] for candidate in candidates}
        result = {"allowed_sources": allowed, "candidates": candidates}
        if not candidates:
            return {**result, "status": "unmatched_in_source_scope"}
        if len(ids) > 1:
            return {**result, "status": "ambiguous_documents"}
        # Identical PDF aliases may have different whitespace in saved text.
        # Ambiguity concerns repeated occurrences within an alias, rather than
        # a harmless difference in raw offsets between copies of the same PDF.
        occurrence_counts = Counter(c["source_pdf"] for c in candidates)
        if any(count > 1 for count in occurrence_counts.values()):
            return {**result, "status": "ambiguous_spans"}
        candidate = candidates[0]
        # Offset metadata may change with PDF whitespace extraction. The same
        # uniquely located quotation keeps its ID across those harmless changes.
        passage_id = stable_id("passage", candidate["document_id"], page,
                               WS.sub(" ", quote).strip())
        return {**result, **candidate, "status": "resolved", "passage_id": passage_id,
                "source_aliases": sorted({c["source_pdf"] for c in candidates}),
                "quote_verified": True}
