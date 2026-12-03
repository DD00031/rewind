"""Data shared by all stat families: listens in range, full history, display names, helpers."""

from __future__ import annotations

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
    _track_names: dict = field(default_factory=dict)
    _artist_names: dict = field(default_factory=dict)
    _album_names: dict = field(default_factory=dict)

    # -- display names (most common spelling across history) -------------------
    def build_names(self) -> None:
        t: dict[str, Counter] = defaultdict(Counter)
        a: dict[str, Counter] = defaultdict(Counter)
        r: dict[str, Counter] = defaultdict(Counter)
        for x in self.history:
            t[x.track_key][(x.track, x.artist, x.album, x.recording_mbid, x.release_mbid)] += 1
            a[x.artist_key][x.artist] += 1
            if x.release_key:
                r[x.release_key][(x.album, x.artist, x.release_mbid)] += 1
        self._track_names = {k: c.most_common(1)[0][0] for k, c in t.items()}
        self._artist_names = {k: c.most_common(1)[0][0] for k, c in a.items()}
        self._album_names = {k: c.most_common(1)[0][0] for k, c in r.items()}

    def track_ref(self, key: str, plays: int, ms: int) -> TrackRef:
        track, artist, album, rec, rel = self._track_names[key]
        return TrackRef(track=track, artist=artist, album=album, recording_mbid=rec, release_mbid=rel,
                        plays=plays, minutes=round(ms / 60000, 1))

    def artist_ref(self, key: str, plays: int, ms: int) -> ArtistRef:
        return ArtistRef(artist=self._artist_names[key], plays=plays, minutes=round(ms / 60000, 1))

    def album_ref(self, key: str, plays: int, ms: int) -> AlbumRef:
        album, artist, rel = self._album_names[key]
        return AlbumRef(album=album, artist=artist, release_mbid=rel, plays=plays, minutes=round(ms / 60000, 1))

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


def load_context(store: Store, cfg: Config, start: date, end: date, label: str, year: int | None) -> Context:
    tz = cfg.tz
    avg = cfg.stats.average_track_ms
    s_utc, e_utc = local_bounds_utc(cfg, start, end)
    # Enrichment (milestone 2) will supply better durations; until then listen metadata, then the average.
    cur = store.con.execute(
        "SELECT listened_at, track_name, artist_name, release_name, artist_key, track_key, release_key, "
        "recording_mbid, release_mbid, duration_ms, origin "
        "FROM listens WHERE NOT is_duplicate AND listened_at < ? ORDER BY listened_at",
        [e_utc],
    )
    history: list[L] = []
    pa_cache: dict[str, str] = {}
    while batch := cur.fetchmany(50_000):
        for ts, track, artist, album, ak, tk, rk, rec, rel, dur, origin in batch:
            local = ts.replace(tzinfo=UTC).astimezone(tz)
            pa = pa_cache.get(artist)
            if pa is None:
                pa = pa_cache[artist] = primary_artist(artist)
            history.append(L(local, local.date(), track, pa, album, ak, tk, rk, rec, rel,
                             dur if dur else avg, not dur, origin))
    listens = [x for x in history if x.day >= start]
    dups = store.con.execute(
        "SELECT count(*) FROM listens WHERE is_duplicate AND listened_at >= ? AND listened_at < ?", [s_utc, e_utc]
    ).fetchall()[0][0]
    ctx = Context(cfg=cfg, label=label, year=year, start=start, end=end, listens=listens,
                  history=history, duplicates_excluded=dups)
    ctx.build_names()
    if listens:
        ctx.capabilities.add("listens")
    if ctx.history_before_days >= cfg.stats.discovery_baseline_days:
        ctx.capabilities.add("history")
    if len({x.local.year for x in history}) >= 2:
        ctx.capabilities.add("multi_year")
    return ctx
