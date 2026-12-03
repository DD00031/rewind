"""Match listened tracks to Navidrome songs: MBID, then normalized artist/title(/album), then fuzzy."""

from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher

from rewind.ingest.parse import normalize, primary_artist
from rewind.store.db import Store

_NOISE = re.compile(
    r"\s*[\(\[][^)\]]*(?:remaster|remix|version|edit|live|mono|stereo|deluxe|feat\.?|ft\.?|with )[^)\]]*[\)\]]"
    r"|\s+-\s+.*(?:remaster|version|edit|live|mono|stereo|mix).*$",
    re.IGNORECASE,
)


def clean_title(title: str) -> str:
    return normalize(_NOISE.sub("", title or "")) or normalize(title)


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def match_tracks(store: Store, min_confidence: float = 0.8) -> dict[str, int]:
    con = store.con
    songs = con.execute("SELECT id, title, artist, album, mbid FROM nd_songs").fetchall()
    by_mbid = {mbid: sid for sid, _, _, _, mbid in songs if mbid}
    exact: dict[tuple, list] = defaultdict(list)
    cleaned: dict[tuple, list] = defaultdict(list)
    by_artist: dict[str, list] = defaultdict(list)
    for sid, title, artist, album, _ in songs:
        ak = normalize(primary_artist(artist or ""))
        exact[(ak, normalize(title))].append((sid, normalize(album)))
        cleaned[(ak, clean_title(title))].append((sid, normalize(album)))
        by_artist[ak].append((sid, clean_title(title)))
    artist_keys = list(by_artist)

    tracks = con.execute(
        "SELECT track_key, any_value(recording_mbid) FILTER (WHERE recording_mbid IS NOT NULL), "
        "mode(track_name), mode(release_name) FROM listens WHERE NOT is_duplicate GROUP BY track_key"
    ).fetchall()
    out, counts = [], defaultdict(int)
    for tkey, mbid, track, album in tracks:
        ak = tkey.split("\x1f", 1)[0]
        nalbum = normalize(album)
        hit = None
        if mbid and mbid in by_mbid:
            hit = (by_mbid[mbid], "mbid", 1.0)
        for table, key, method, conf in ((exact, (ak, normalize(track)), "exact", 0.95),
                                         (cleaned, (ak, clean_title(track)), "normalized", 0.9)):
            if hit:
                break
            cands = table.get(key)
            if cands:
                same_album = [c for c in cands if c[1] == nalbum]
                hit = ((same_album or cands)[0][0], method, conf if same_album or not nalbum else conf - 0.05)
        if not hit:
            pool = by_artist.get(ak)
            artist_conf = 1.0
            if not pool:  # artist spelled differently: closest artist name
                best_a = max(artist_keys, key=lambda k: _ratio(ak, k), default=None)
                if best_a and _ratio(ak, best_a) >= 0.88:
                    pool, artist_conf = by_artist[best_a], _ratio(ak, best_a)
            if pool:
                ct = clean_title(track)
                sid, title = max(pool, key=lambda p: _ratio(ct, p[1]))
                conf = round(_ratio(ct, title) * artist_conf * 0.9, 3)
                if conf >= min_confidence:
                    hit = (sid, "fuzzy", conf)
        if hit:
            out.append((tkey, hit[0], hit[1], hit[2]))
            counts[hit[1]] += 1
        else:
            out.append((tkey, None, "none", 0.0))
            counts["none"] += 1
    con.execute("BEGIN")
    con.execute("DELETE FROM track_matches")
    if out:
        con.executemany("INSERT INTO track_matches VALUES (?, ?, ?, ?)", out)
    con.execute("COMMIT")
    return dict(counts)
