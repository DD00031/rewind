"""Data shared by all stat families: listens in range, full history, display names, helpers."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta

from rewind.config.settings import Config
from rewind.config.stats_schema import AlbumRef, ArtistRef, TrackRef
from rewind.ingest.parse import primary_artist
from rewind.store.db import Store


@dataclass(slots=True)
class L:
    local: datetime  # aware, configured tz
    day: date
    track: str
    artist: str  # primary artist display string
    album: str | None
    artist_key: str
    track_key: str
    release_key: str | None
    recording_mbid: str | None
    release_mbid: str | None
    ms: int
    estimated: bool
    origin: str
    genre: str | None = None
    release_year: int | None = None


@dataclass
class Context:
    cfg: Config
    label: str
    year: int | None
    start: date
    end: date  # inclusive
    listens: list[L]
    history: list[L]  # everything up to `end`, includes `listens`
    duplicates_excluded: int = 0
    capabilities: set[str] = field(default_factory=set)
    results: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    nd_album_of: dict = field(default_factory=dict)  # track_key -> Navidrome album id
    nd_album_sizes: dict = field(default_factory=dict)  # Navidrome album id -> song count
    covers: dict = field(default_factory=dict)  # release_key -> (file name, palette)
    artist_images: dict = field(default_factory=dict)  # artist_key -> (file name, palette)
    clips: dict = field(default_factory=dict)  # track_key -> file name
    clip_beats: dict = field(default_factory=dict)  # file name -> (bpm, beats)
    media_used: set = field(default_factory=set)  # ("covers" | "artists" | "clips", file name)
    lb_cache: dict = field(default_factory=dict)  # ListenBrainz community data from enrich
    popularity: dict = field(default_factory=dict)  # recording mbid -> (global plays, listeners)
    features: dict = field(default_factory=dict)  # track_key -> (engine, bpm, energy, valence)
    _track_names: dict = field(default_factory=dict)
    _artist_names: dict = field(default_factory=dict)
    _album_names: dict = field(default_factory=dict)
    _track_release: dict = field(default_factory=dict)
    _artist_releases: dict = field(default_factory=dict)

    # -- display names (most common spelling across history) -------------------
    def build_names(self) -> None:
        t: dict[str, Counter] = defaultdict(Counter)
        a: dict[str, Counter] = defaultdict(Counter)
        r: dict[str, Counter] = defaultdict(Counter)
        tr: dict[str, Counter] = defaultdict(Counter)
        ar: dict[str, Counter] = defaultdict(Counter)
        for x in self.history:
            t[x.track_key][(x.track, x.artist, x.album, x.recording_mbid, x.release_mbid)] += 1
            a[x.artist_key][x.artist] += 1
            if x.release_key:
                r[x.release_key][(x.album, x.artist, x.release_mbid)] += 1
                tr[x.track_key][x.release_key] += 1
                ar[x.artist_key][x.release_key] += 1
        self._track_names = {k: c.most_common(1)[0][0] for k, c in t.items()}
        self._artist_names = {k: c.most_common(1)[0][0] for k, c in a.items()}
        self._album_names = {k: c.most_common(1)[0][0] for k, c in r.items()}
        self._track_release = {k: c.most_common(1)[0][0] for k, c in tr.items()}
        self._artist_releases = {k: [rk for rk, _ in c.most_common()] for k, c in ar.items()}

    # -- media ---------------------------------------------------------------------
    def _cover(self, release_key: str | None) -> tuple[str | None, list[str] | None]:
        hit = self.covers.get(release_key) if release_key else None
        if not hit:
            return None, None
        self.media_used.add(("covers", hit[0]))
        return f"media/covers/{hit[0]}", hit[1]

    def _clip(self, track_key: str) -> str | None:
        name = self.clips.get(track_key)
        if not name:
            return None
        self.media_used.add(("clips", name))
        return f"media/clips/{name}"

    def track_ref(self, key: str, plays: int, ms: int) -> TrackRef:
        track, artist, album, rec, rel = self._track_names[key]
        cover, palette = self._cover(self._track_release.get(key))
        return TrackRef(track=track, artist=artist, album=album, recording_mbid=rec, release_mbid=rel,
                        plays=plays, minutes=round(ms / 60000, 1), cover=cover, palette=palette,
                        clip=self._clip(key))

    def artist_ref(self, key: str, plays: int, ms: int) -> ArtistRef:
        cover = palette = None
        for rk in self._artist_releases.get(key, []):
            cover, palette = self._cover(rk)
            if cover:
                break
        image = None
        hit = self.artist_images.get(key)
        if hit:
            self.media_used.add(("artists", hit[0]))
            image, palette = f"media/artists/{hit[0]}", palette or hit[1]
        return ArtistRef(artist=self._artist_names[key], plays=plays, minutes=round(ms / 60000, 1),
                         cover=cover, image=image, palette=palette)

    def album_ref(self, key: str, plays: int, ms: int) -> AlbumRef:
        album, artist, rel = self._album_names[key]
        cover, palette = self._cover(key)
        return AlbumRef(album=album, artist=artist, release_mbid=rel, plays=plays, minutes=round(ms / 60000, 1),
                        cover=cover, palette=palette)

    @property
    def history_before_days(self) -> int:
        if not self.history or self.history[0].day >= self.start:
            return 0
        return (self.start - self.history[0].day).days

    def months(self) -> list[str]:
        out, y, m = [], self.start.year, self.start.month
        while (y, m) <= (self.end.year, self.end.month):
            out.append(f"{y:04d}-{m:02d}")
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        return out


Agg = dict[str, list[int]]  # key -> [plays, ms]


def aggregate(ls: Iterable[L], key: Callable[[L], str | None]) -> Agg:
    out: Agg = {}
    for x in ls:
        k = key(x)
        if k is None:
            continue
        v = out.get(k)
        if v is None:
            out[k] = [1, x.ms]
        else:
            v[0] += 1
            v[1] += x.ms
    return out


def ranked(agg: Agg, n: int | None = None) -> list[tuple[str, int, int]]:
    items = sorted(agg.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))
    if n is not None:
        items = items[:n]
    return [(k, v[0], v[1]) for k, v in items]


def season_of(month: int) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(month, "autumn")


def local_bounds_utc(cfg: Config, start: date, end: date) -> tuple[datetime, datetime]:
    """Naive-UTC [start, end+1day) bounds for a local-date range."""
    tz = cfg.tz
    s = datetime.combine(start, time(), tz).astimezone(UTC).replace(tzinfo=None)
    e = datetime.combine(end + timedelta(days=1), time(), tz).astimezone(UTC).replace(tzinfo=None)
    return s, e


ENRICH_SQL = """
WITH l AS (
    SELECT track_key, any_value(recording_mbid) AS rec, any_value(artist_mbids[1]) AS amb
    FROM listens WHERE NOT is_duplicate GROUP BY 1
)
SELECT l.track_key, s.duration_ms, r.length_ms, r.first_release_year, s.year,
       r.genres[1], a.genres[1], s.genre, s.album_id
FROM l
LEFT JOIN track_matches m ON m.track_key = l.track_key
LEFT JOIN nd_songs s ON s.id = m.nd_song_id
LEFT JOIN mb_recordings r ON r.mbid = l.rec AND r.status = 'ok'
LEFT JOIN mb_artists a ON a.mbid = coalesce(r.artist_mbids[1], l.amb) AND a.status = 'ok'
"""
_GENRE_SPLIT = re.compile(r"\s*[;/,|]\s*")


def _genre(*candidates: str | None) -> str | None:
    for g in candidates:
        if g:
            g = _GENRE_SPLIT.split(g.strip())[0].strip().lower()
            if g:
                return g
    return None


def load_context(store: Store, cfg: Config, start: date, end: date, label: str, year: int | None) -> Context:
    tz = cfg.tz
    avg = cfg.stats.average_track_ms
    s_utc, e_utc = local_bounds_utc(cfg, start, end)
    con = store.con

    # Per-track enrichment. Duration order: Navidrome, MusicBrainz, the listen itself, the configured average.
    enrich: dict[str, tuple] = {}
    nd_album_of: dict[str, str] = {}
    this_year = datetime.now(tz).year
    for tk, nd_ms, mb_ms, mb_year, nd_year, rec_genre, art_genre, nd_genre, album_id in con.execute(ENRICH_SQL).fetchall():
        yr = mb_year or nd_year
        yr = yr if yr and 1900 <= yr <= this_year else None
        enrich[tk] = (nd_ms or mb_ms, yr, _genre(rec_genre, art_genre, nd_genre))
        if album_id:
            nd_album_of[tk] = album_id

    cur = con.execute(
        "SELECT listened_at, track_name, artist_name, release_name, artist_key, track_key, release_key, "
        "recording_mbid, release_mbid, duration_ms, origin "
        "FROM listens WHERE NOT is_duplicate AND listened_at < ? ORDER BY listened_at",
        [e_utc],
    )
    history: list[L] = []
    pa_cache: dict[str, str] = {}
    none = (None, None, None)
    while batch := cur.fetchmany(50_000):
        for ts, track, artist, album, ak, tk, rk, rec, rel, dur, origin in batch:
            local = ts.replace(tzinfo=UTC).astimezone(tz)
            pa = pa_cache.get(artist)
            if pa is None:
                pa = pa_cache[artist] = primary_artist(artist)
            e_ms, e_year, e_genre = enrich.get(tk, none)
            ms = e_ms or dur
            history.append(L(local, local.date(), track, pa, album, ak, tk, rk, rec, rel,
                             ms or avg, not ms, origin, e_genre, e_year))
    listens = [x for x in history if x.day >= start]
    dups = con.execute(
        "SELECT count(*) FROM listens WHERE is_duplicate AND listened_at >= ? AND listened_at < ?", [s_utc, e_utc]
    ).fetchall()[0][0]
    ctx = Context(cfg=cfg, label=label, year=year, start=start, end=end, listens=listens,
                  history=history, duplicates_excluded=dups)
    ctx.nd_album_of = nd_album_of
    ctx.nd_album_sizes = dict(con.execute(
        "SELECT album_id, count(*) FROM nd_songs WHERE album_id IS NOT NULL GROUP BY 1").fetchall())
    ctx.covers = {rk: (path, palette) for rk, path, palette in
                  con.execute("SELECT release_key, path, palette FROM covers WHERE path IS NOT NULL").fetchall()
                  if (cfg.media_dir / "covers" / path).is_file()}
    ctx.artist_images = {k: (path, palette) for k, path, palette in
                         con.execute("SELECT artist_key, path, palette FROM artist_images WHERE path IS NOT NULL").fetchall()
                         if (cfg.media_dir / "artists" / path).is_file()}
    rows = con.execute("SELECT track_key, path, bpm, beats, duration_ms FROM clips").fetchall()
    ctx.clips = {tk: path for tk, path, *_ in rows if (cfg.media_dir / "clips" / path).is_file()}
    ctx.clip_beats = {path: (bpm, list(beats), (ms or 30_000) / 1000) for _, path, bpm, beats, ms in rows if bpm and beats}
    for key, value in con.execute("SELECT key, value FROM lb_cache").fetchall():
        ctx.lb_cache[key] = json.loads(value) if isinstance(value, str) else value
    ctx.popularity = {m: (lc or 0, uc or 0) for m, lc, uc in
                      con.execute("SELECT mbid, listen_count, user_count FROM lb_popularity WHERE user_count IS NOT NULL").fetchall()}
    ctx.features = {k: (e, b, en, v) for k, e, b, en, v in
                    con.execute("SELECT track_key, engine, bpm, energy, valence FROM audio_features WHERE energy IS NOT NULL").fetchall()}
    ctx.build_names()
    if ctx.features:
        ctx.capabilities.add("audio_features")
    if ctx.lb_cache.get("similar_users"):
        ctx.capabilities.add("similar_users")
    if ctx.popularity:
        ctx.capabilities.add("popularity")
    if listens:
        ctx.capabilities.add("listens")
        n = len(listens)
        for cap, share in (("genres", sum(x.genre is not None for x in listens) / n),
                           ("release_years", sum(x.release_year is not None for x in listens) / n)):
            if share >= 0.3:
                ctx.capabilities.add(cap)
                if share < 0.7:
                    ctx.warnings.append(f"{cap.replace('_', ' ')} known for only {share:.0%} of listens.")
        if nd_album_of:
            ctx.capabilities.add("tracklists")
    if ctx.history_before_days >= cfg.stats.discovery_baseline_days:
        ctx.capabilities.add("history")
    if len({x.local.year for x in history}) >= 2:
        ctx.capabilities.add("multi_year")
    return ctx
