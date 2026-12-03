"""AI results in DuckDB, tied to a fingerprint of the stats they were made from.

`rewind stats` re-attaches them when the numbers haven't changed, so regenerating stats keeps the
captions; when the year's data changes, stale text is dropped rather than shown with wrong numbers.
"""

from __future__ import annotations

import hashlib
import json

from rewind.config.stats_schema import AIResults, Stats
from rewind.store.db import Store


def fingerprint(stats: Stats) -> str:
    """The numbers the AI text talks about."""
    s = stats
    key = {
        "label": s.meta.label, "listens": s.meta.listens,
        "totals": s.totals.model_dump(mode="json") if s.totals else None,
        "tops": [[t.track, t.artist, t.plays] for t in (s.tops.tracks[:10] if s.tops else [])]
        + [[a.artist, a.plays] for a in (s.tops.artists[:10] if s.tops else [])],
        "eras": [[e.start.isoformat(), e.end.isoformat(), e.artists] for e in s.eras or []],
    }
    return hashlib.sha1(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()[:16]


def save(store: Store, stats: Stats, kind: str, value, model: str | None = None) -> None:
    store.con.execute("INSERT OR REPLACE INTO ai_results (label, kind, fingerprint, value, model) VALUES (?, ?, ?, ?, ?)",
                      [stats.meta.label, kind, fingerprint(stats), json.dumps(value), model])


def load(store: Store, stats: Stats) -> dict[str, tuple[object, str | None]]:
    rows = store.con.execute("SELECT kind, value, model FROM ai_results WHERE label = ? AND fingerprint = ?",
                             [stats.meta.label, fingerprint(stats)]).fetchall()
    return {k: (json.loads(v) if isinstance(v, str) else v, m) for k, v, m in rows}


def attach(store: Store, stats: Stats) -> Stats:
    """Apply stored AI results to freshly computed stats (in place)."""
    from rewind.config.stats_schema import Book

    got = load(store, stats)
    if not got:
        return stats
    ai: dict = {}
    story, model = got.get("story", (None, None))
    if story:
        ai["model"] = model
        names = story.get("eras") or []
        if stats.eras and len(names) == len(stats.eras):
            for era, name in zip(stats.eras, names):
                era.name, era.name_source = name, "llm"
        if stats.book and story.get("book"):
            b = story["book"]
            stats.book = Book(title=b["title"], subtitle=b["subtitle"],
                              chapters=[e.name for e in stats.eras] if stats.eras else stats.book.chapters, source="llm")
        if stats.sound_status and story.get("sound_status"):
            stats.sound_status.text = story["sound_status"]
    caps, model = got.get("captions", (None, None))
    if caps:
        ai["captions"], ai["model"] = caps, ai.get("model") or model
    voice, _ = got.get("voice", (None, None))
    if voice:
        ai["voice"] = voice
    art, engine = got.get("art", (None, None))
    if art:
        ai["art"], ai["art_engine"] = art, engine
    stats.ai = AIResults.model_validate(ai)
    return stats
