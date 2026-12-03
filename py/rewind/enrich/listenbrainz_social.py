"""ListenBrainz community data: similar users (audio twin) and global recording popularity (obscure picks).
Fetched during `rewind enrich` and stored, so stats never need the network."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime

from rewind.ingest.listenbrainz_api import LBClient
from rewind.store.db import Store

POPULARITY_BATCH = 100


def set_cache(store: Store, key: str, value) -> None:
    store.con.execute("INSERT OR REPLACE INTO lb_cache VALUES (?, ?::JSON, current_timestamp)", [key, json.dumps(value)])


def get_cache(store: Store, key: str):
    rows = store.con.execute("SELECT value FROM lb_cache WHERE key = ?", [key]).fetchall()
    if not rows:
        return None
    v = rows[0][0]
    return json.loads(v) if isinstance(v, str) else v


def twin_key(user: str, range_: str) -> str:
    return f"top_recordings:{user}:{range_}"


def enrich_social(store: Store, client: LBClient, user: str, min_plays: int = 3, limit: int = 2000,
                  progress: Callable[[str, int, int], None] | None = None) -> dict:
    out: dict = {}
    similar = client.similar_users(user)
    set_cache(store, "similar_users", similar)
    out["similar_users"] = len(similar)
    if similar:
        twin = similar[0]["user_name"]
        for range_ in ("this_year", "all_time"):
            set_cache(store, twin_key(twin, range_), client.top_recordings(twin, range_, 10))
        set_cache(store, "twin_fetched_year", datetime.now().year)

    mbids = [r[0] for r in store.con.execute(
        "SELECT recording_mbid FROM listens WHERE NOT is_duplicate AND recording_mbid IS NOT NULL "
        "AND recording_mbid NOT IN (SELECT mbid FROM lb_popularity) "
        "GROUP BY 1 HAVING count(*) >= ? ORDER BY count(*) DESC LIMIT ?", [min_plays, limit]).fetchall()]
    for i in range(0, len(mbids), POPULARITY_BATCH):
        if progress:
            progress("popularity", i, len(mbids))
        batch = mbids[i:i + POPULARITY_BATCH]
        got = {r.get("recording_mbid"): r for r in client.recording_popularity(batch)}
        store.con.executemany("INSERT OR REPLACE INTO lb_popularity VALUES (?, ?, ?)", [
            (m, (got.get(m) or {}).get("total_listen_count"), (got.get(m) or {}).get("total_user_count")) for m in batch])
    out["popularity"] = len(mbids)
    return out
