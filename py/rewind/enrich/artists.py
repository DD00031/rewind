"""Artist photos: Navidrome's artist info first (it already knows your library), then MusicBrainz →
Wikidata → Wikimedia Commons as a fallback. Files are cached in data/media/artists.

Artists without a photo keep using the cover of their most played album, so nothing breaks when
neither source has one.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from rewind.enrich.http import PoliteClient
from rewind.ingest.parse import normalize, primary_artist
from rewind.media.palette import extract_palette
from rewind.store.db import Store

# Last.fm's grey star, which Navidrome passes through when Last.fm has no picture.
LASTFM_PLACEHOLDER = "2a96cbd8b46e442fc41c2b86b821562f"
WIKIDATA = "https://www.wikidata.org/wiki/Special:EntityData/{}.json"
COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=600"


def artist_image_name(artist_key: str) -> str:
    return hashlib.sha1(artist_key.encode()).hexdigest()[:16] + ".jpg"


def _is_image(r) -> bool:
    return r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) > 200


def from_navidrome(nd, name: str, key: str) -> bytes | None:
    """Exact (normalized) name match in the library, then getArtistInfo2's image URL."""
    try:
        res = nd.call("search3", query=name, artistCount=5, albumCount=0, songCount=0)
    except Exception:
        return None
    for a in (res.get("searchResult3") or {}).get("artist") or []:
        if normalize(primary_artist(a.get("name") or "")) != key:
            continue
        try:
            info = nd.call("getArtistInfo2", id=a["id"]).get("artistInfo2") or {}
        except Exception:
            return None
        for field in ("largeImageUrl", "mediumImageUrl"):
            url = info.get(field)
            if not url or LASTFM_PLACEHOLDER in url:
                continue
            try:
                r = nd.http.get(url)
            except Exception:
                continue
            if _is_image(r):
                return r.content
        return None
    return None


def from_wikidata(mb, web: PoliteClient, artist_mbid: str) -> bytes | None:
    """MusicBrainz artist → its Wikidata link → the item's image (P18) on Wikimedia Commons."""
    data = mb.artist_urls(artist_mbid)
    qid = None
    for rel in data.get("relations") or []:
        url = ((rel.get("url") or {}).get("resource")) or ""
        if rel.get("type") == "wikidata" and "/wiki/Q" in url:
            qid = url.rsplit("/", 1)[-1]
            break
    if not qid:
        return None
    r = web.get(WIKIDATA.format(qid))
    if r.status_code != 200:
        return None
    try:
        claims = r.json()["entities"][qid]["claims"]
        file = claims["P18"][0]["mainsnak"]["datavalue"]["value"]
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    img = web.get(COMMONS.format(quote(file.replace(" ", "_"))))
    return img.content if _is_image(img) else None


def enrich_artist_images(store: Store, out_dir: Path, navidrome=None, mb=None, web: PoliteClient | None = None,
                         limit: int = 100, progress: Callable[[str, int, int], None] | None = None) -> dict[str, int]:
    """Fetch photos for the most played artists that haven't been tried yet."""
    con = store.con
    rows = con.execute(
        """
        SELECT l.artist_key, mode(l.artist_name),
               coalesce(any_value(l.artist_mbids[1]) FILTER (WHERE len(l.artist_mbids) > 0),
                        any_value(r.artist_mbids[1]) FILTER (WHERE len(r.artist_mbids) > 0))
        FROM listens l
        LEFT JOIN mb_recordings r ON r.mbid = l.recording_mbid
        WHERE NOT l.is_duplicate
          AND l.artist_key NOT IN (SELECT artist_key FROM artist_images)
        GROUP BY 1 ORDER BY count(*) DESC LIMIT ?
        """, [limit]).fetchall()
    out_dir.mkdir(parents=True, exist_ok=True)
    got = {"navidrome": 0, "wikidata": 0, "none": 0}
    for i, (key, name, mbid) in enumerate(rows):
        if progress:
            progress("artists", i, len(rows))
        data = source = None
        if navidrome is not None:
            data, source = from_navidrome(navidrome, primary_artist(name), key), "navidrome"
        if data is None and mbid and mb is not None and web is not None:
            try:
                data, source = from_wikidata(mb, web, mbid), "wikidata"
            except Exception:
                data = None
        if data is None:
            con.execute("INSERT OR REPLACE INTO artist_images VALUES (?, NULL, 'none', NULL)", [key])
            got["none"] += 1
            continue
        path = out_dir / artist_image_name(key)
        path.write_bytes(data)
        try:
            palette = extract_palette(path)
        except Exception:
            palette = None
        con.execute("INSERT OR REPLACE INTO artist_images VALUES (?, ?, ?, ?)", [key, path.name, source, palette])
        got[source] += 1
    return got
