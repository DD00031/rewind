"""Album art: Cover Art Archive first, Navidrome as fallback. Files are cached in data/media/covers."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from rewind.enrich.http import PoliteClient
from rewind.media.palette import extract_palette
from rewind.store.db import Store

CAA = "https://coverartarchive.org"


def cover_name(release_key: str) -> str:
    return hashlib.sha1(release_key.encode()).hexdigest()[:16] + ".jpg"


def enrich_covers(store: Store, covers_dir: Path, caa: PoliteClient | None, navidrome=None, limit: int = 300,
                  progress: Callable[[str, int, int], None] | None = None) -> dict[str, int]:
    """Fetch covers for the most played releases that don't have one yet."""
    con = store.con
    rows = con.execute(
        """
        SELECT l.release_key, any_value(l.release_mbid) FILTER (WHERE l.release_mbid IS NOT NULL),
               any_value(s.cover_art) FILTER (WHERE s.cover_art IS NOT NULL)
        FROM listens l
        LEFT JOIN track_matches m ON m.track_key = l.track_key
        LEFT JOIN nd_songs s ON s.id = m.nd_song_id
        WHERE NOT l.is_duplicate AND l.release_key IS NOT NULL
          AND l.release_key NOT IN (SELECT release_key FROM covers WHERE path IS NOT NULL)
        GROUP BY 1 ORDER BY count(*) DESC LIMIT ?
        """, [limit]).fetchall()
    covers_dir.mkdir(parents=True, exist_ok=True)
    got = {"caa": 0, "navidrome": 0, "none": 0}
    for i, (rkey, release_mbid, nd_cover) in enumerate(rows):
        if progress:
            progress("covers", i, len(rows))
        path, source, data = covers_dir / cover_name(rkey), None, None
        if release_mbid and caa is not None:
            r = caa.get(f"{CAA}/release/{release_mbid}/front-500")
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                data, source = r.content, "caa"
        if data is None and nd_cover and navidrome is not None:
            try:
                data, source = navidrome.cover(nd_cover, size=600), "navidrome"
            except Exception:
                data = None
        if data is None:
            con.execute("INSERT OR REPLACE INTO covers VALUES (?, NULL, 'none', NULL)", [rkey])
            got["none"] += 1
            continue
        path.write_bytes(data)
        try:
            palette = extract_palette(path)
        except Exception:
            palette = None
        con.execute("INSERT OR REPLACE INTO covers VALUES (?, ?, ?, ?)", [rkey, path.name, source, palette])
        got[source] += 1
    return got
