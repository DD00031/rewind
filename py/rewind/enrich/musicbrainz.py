"""MusicBrainz: genres, first release year, recording length, artist country.

1 request/s with a proper User-Agent. Every response (including 404s) is cached on disk forever,
so re-runs and table rebuilds need no network.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from rewind.enrich.http import PoliteClient
from rewind.store.db import Store

MB = "https://musicbrainz.org/ws/2"


class MusicBrainz:
    def __init__(self, cache_dir: Path, client: PoliteClient | None = None):
        self.cache = cache_dir
        self.client = client or PoliteClient(1.0)

    def _lookup(self, entity: str, mbid: str, inc: str, cache_as: str | None = None) -> dict:
        path = self.cache / (cache_as or entity) / f"{mbid}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        r = self.client.get(f"{MB}/{entity}/{mbid}", params={"inc": inc, "fmt": "json"})
        if r.status_code in (400, 404):
            data = {"_status": "not_found"}
        else:
            r.raise_for_status()
            data = r.json()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return data

    def recording(self, mbid: str) -> dict:
        return self._lookup("recording", mbid, "genres+artist-credits")

    def artist(self, mbid: str) -> dict:
        return self._lookup("artist", mbid, "genres")

    def artist_urls(self, mbid: str) -> dict:
        """Links (Wikidata, official site, ...), cached apart from the genre lookup."""
        return self._lookup("artist", mbid, "url-rels", cache_as="artist-urls")

    def is_cached(self, entity: str, mbid: str) -> bool:
        return (self.cache / entity / f"{mbid}.json").exists()


def top_genres(obj: dict, n: int = 3) -> list[str]:
    gs = sorted(obj.get("genres") or [], key=lambda g: (-(g.get("count") or 0), g.get("name", "")))
    return [g["name"] for g in gs[:n] if g.get("name")]


def _year(date: str | None) -> int | None:
    try:
        return int(date[:4]) if date else None
    except ValueError:
        return None


def recording_row(mbid: str, d: dict) -> tuple:
    if d.get("_status") == "not_found":
        return (mbid, "not_found", None, None, None, None)
    artists = [c["artist"]["id"] for c in d.get("artist-credit") or [] if isinstance(c, dict) and c.get("artist")]
    return (mbid, "ok", d.get("length"), _year(d.get("first-release-date")), top_genres(d) or None, artists or None)


def artist_row(mbid: str, d: dict) -> tuple:
    if d.get("_status") == "not_found":
        return (mbid, "not_found", None, None, None)
    country = d.get("country") or ((d.get("area") or {}).get("iso-3166-1-codes") or [None])[0]
    return (mbid, "ok", d.get("name"), country, top_genres(d) or None)


def enrich_musicbrainz(store: Store, mb: MusicBrainz, limit: int | None = None,
                       progress: Callable[[str, int, int], None] | None = None) -> dict[str, int]:
    """Look up recordings (most played first), then their artists. Resumable: done rows are skipped."""
    con = store.con
    recs = [r[0] for r in con.execute(
        "SELECT recording_mbid FROM listens WHERE NOT is_duplicate AND recording_mbid IS NOT NULL "
        "AND recording_mbid NOT IN (SELECT mbid FROM mb_recordings) GROUP BY 1 ORDER BY count(*) DESC"
    ).fetchall()]
    if limit is not None:
        recs = recs[:limit]
    for i, mbid in enumerate(recs):
        if progress:
            progress("recordings", i, len(recs))
        con.execute("INSERT OR REPLACE INTO mb_recordings VALUES (?, ?, ?, ?, ?, ?)",
                    list(recording_row(mbid, mb.recording(mbid))))

    artists = [r[0] for r in con.execute(
        "WITH a AS ("
        "  SELECT unnest(artist_mbids) AS mbid FROM listens WHERE NOT is_duplicate AND artist_mbids IS NOT NULL"
        "  UNION ALL SELECT unnest(artist_mbids) FROM mb_recordings WHERE artist_mbids IS NOT NULL)"
        "SELECT mbid FROM a WHERE mbid NOT IN (SELECT mbid FROM mb_artists) GROUP BY 1 ORDER BY count(*) DESC"
    ).fetchall()]
    if limit is not None:
        artists = artists[:limit]
    for i, mbid in enumerate(artists):
        if progress:
            progress("artists", i, len(artists))
        con.execute("INSERT OR REPLACE INTO mb_artists VALUES (?, ?, ?, ?, ?)", list(artist_row(mbid, mb.artist(mbid))))
    return {"recordings": len(recs), "artists": len(artists)}
