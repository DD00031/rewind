"""Import a ListenBrainz export ZIP.

Documented layout (2025): user.json, listens/<year>/<month>.jsonl, feedback.jsonl,
pinned_recording.jsonl. Older exports were a single JSON array. The format is detected per file
instead of assumed; parsing streams so large histories don't need to fit in memory.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath

import ijson

from rewind.ingest.parse import ListenRow, parse_listen
from rewind.store.origin import OriginClassifier

NOT_LISTENS = {"user.json", "feedback.jsonl", "feedback.json", "pinned_recording.jsonl", "pinned_recording.json"}
BATCH = 5_000


class ExportFormatError(ValueError):
    pass


def _candidates(names: list[str]) -> list[str]:
    files = [n for n in names if not n.endswith("/") and not PurePosixPath(n).name.startswith(".")]
    data = [n for n in files if n.lower().endswith((".json", ".jsonl")) and PurePosixPath(n).name.lower() not in NOT_LISTENS]
    hinted = [n for n in data if "listen" in n.lower()]
    return sorted(hinted or data)


def _first_byte(zf: zipfile.ZipFile, name: str) -> bytes:
    with zf.open(name) as fh:
        while chunk := fh.read(4096):
            stripped = chunk.lstrip(b" \t\r\n\xef\xbb\xbf")
            if stripped:
                return stripped[:1]
    return b""


def _iter_objects(zf: zipfile.ZipFile, name: str) -> Iterator[dict]:
    first = _first_byte(zf, name)
    if first == b"[":
        with zf.open(name) as fh:
            yield from ijson.items(fh, "item", use_float=True)
        return
    if first != b"{":
        return
    # JSONL, or a single (possibly pretty-printed) object holding a list of listens.
    with zf.open(name) as fh:
        text = io.TextIOWrapper(fh, encoding="utf-8-sig")
        first_line = True
        for line in text:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                if first_line:
                    break  # not JSONL; fall through to whole-document parse
                raise
            first_line = False
            yield obj
        else:
            return
    with zf.open(name) as fh:
        doc = json.load(fh)
    listens = (doc.get("payload") or {}).get("listens") or doc.get("listens") or []
    yield from listens


def iter_export(
    path: Path, classifier: OriginClassifier, on_file: Callable[[str], None] | None = None
) -> Iterator[list[ListenRow]]:
    """Yield batches of parsed rows from an export ZIP (or a bare .json/.jsonl file)."""
    path = Path(path)
    if not zipfile.is_zipfile(path):
        raise ExportFormatError(f"{path} is not a ZIP file")
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        files = _candidates(names)
        parsed = 0
        batch: list[ListenRow] = []
        for name in files:
            if on_file:
                on_file(name)
            for obj in _iter_objects(zf, name):
                row = parse_listen(obj, "lb_export", classifier)
                if row is None:
                    continue
                parsed += 1
                batch.append(row)
                if len(batch) >= BATCH:
                    yield batch
                    batch = []
        if batch:
            yield batch
        if parsed == 0:
            listing = "\n  ".join(names[:50]) + ("\n  ..." if len(names) > 50 else "")
            raise ExportFormatError(
                "No listens recognized in this export. Expected listens/<year>/<month>.jsonl "
                f"or a JSON array of listens. Files found:\n  {listing}"
            )
