"""Mark duplicate listens (same track + artist within a time window). Rows are kept, only flagged."""

from __future__ import annotations

import json

import pyarrow as pa

from rewind.config.settings import Config
from rewind.store.db import Store
from rewind.store.origin import OriginClassifier

_SOURCE_PRIORITY = {"lb_api": 0, "lb_export": 1}


def run_dedup(store: Store, window_seconds: int) -> int:
    """Recompute duplicate flags for the whole table. Returns the number of duplicates.

    Per track key, listens are walked in time order. A listen within `window_seconds` of the last
    *kept* listen is a duplicate of it. Comparing to the kept one (not the previous one) stops a
    chain of near listens from swallowing a real repeat play.
    """
    rows = store.con.execute(
        "SELECT id, track_key, epoch(listened_at), ingest_source, recording_mbid IS NOT NULL "
        "FROM listens ORDER BY track_key, listened_at"
    ).fetchall()
    # Within the same second prefer rows with an MBID, then API rows.
    rows.sort(key=lambda r: (r[1], r[2], not r[4], _SOURCE_PRIORITY.get(r[3], 9)))
    dup_ids: list[str] = []
    dup_of: list[str] = []
    last_key = None
    kept_id = None
    kept_ts = 0.0
    for id_, key, ts, _src, _mbid in rows:
        if key == last_key and ts - kept_ts <= window_seconds:
            dup_ids.append(id_)
            dup_of.append(kept_id)
            continue
        last_key, kept_id, kept_ts = key, id_, ts

    con = store.con
    con.execute("BEGIN")
    try:
        con.execute("UPDATE listens SET is_duplicate = false, duplicate_of = NULL WHERE is_duplicate")
        if dup_ids:
            con.register("dups", pa.table({"id": dup_ids, "duplicate_of": dup_of}))
            con.execute(
                "UPDATE listens SET is_duplicate = true, duplicate_of = dups.duplicate_of "
                "FROM dups WHERE listens.id = dups.id"
            )
            con.unregister("dups")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return len(dup_ids)


def reclassify(store: Store, cfg: Config) -> dict[str, int]:
    """Re-run origin rules over stored raw listens (after editing origin_rules)."""
    classifier = OriginClassifier(cfg.origin_rules)
    ids, origins = [], []
    cur = store.con.execute("SELECT id, raw FROM listens")
    while batch := cur.fetchmany(10_000):
        for id_, raw in batch:
            obj = json.loads(raw) if isinstance(raw, str) else raw
            ai = ((obj or {}).get("track_metadata") or {}).get("additional_info") or {}
            ids.append(id_)
            origins.append(classifier.classify(ai))
    if ids:
        store.con.register("cls", pa.table({"id": ids, "origin": origins}))
        store.con.execute("UPDATE listens SET origin = cls.origin FROM cls WHERE listens.id = cls.id")
        store.con.unregister("cls")
    return dict(store.con.execute("SELECT origin, count(*) FROM listens GROUP BY 1").fetchall())
