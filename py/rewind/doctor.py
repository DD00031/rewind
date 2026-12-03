"""`rewind doctor`: data coverage, origin split, warnings."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from rewind.config.settings import Config
from rewind.store.db import Store

BAR = {"spotify": "█", "navidrome": "▓", "other": "░"}


@dataclass
class Report:
    total: int = 0
    duplicates: int = 0
    by_source: dict[str, int] = field(default_factory=dict)
    by_origin: dict[str, int] = field(default_factory=dict)
    clients: list[tuple] = field(default_factory=list)  # (origin, submission_client, music_service, count)
    months: list[tuple[str, dict[str, int]]] = field(default_factory=list)
    missing_duration_share: float = 0.0
    mbid_share: float = 0.0
    enrichment: dict[str, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def build_report(store: Store, cfg: Config) -> Report:
    con = store.con
    rep = Report()
    rep.total = store.count()
    if rep.total == 0:
        rep.warnings.append("No listens stored yet. Run `rewind ingest --api` or `rewind ingest --export PATH`.")
        return rep
    rep.duplicates = con.execute("SELECT count(*) FROM listens WHERE is_duplicate").fetchall()[0][0]
    rep.by_source = dict(con.execute("SELECT ingest_source, count(*) FROM listens GROUP BY 1 ORDER BY 2 DESC").fetchall())
    rep.by_origin = dict(
        con.execute("SELECT origin, count(*) FROM listens WHERE NOT is_duplicate GROUP BY 1 ORDER BY 2 DESC").fetchall()
    )
    rep.clients = con.execute(
        "SELECT origin, coalesce(submission_client, '-'), coalesce(music_service, '-'), count(*) "
        "FROM listens WHERE NOT is_duplicate GROUP BY ALL ORDER BY 4 DESC LIMIT 15"
    ).fetchall()
    rep.missing_duration_share, rep.mbid_share = con.execute(
        "SELECT avg((duration_ms IS NULL)::INT), avg((recording_mbid IS NOT NULL)::INT) FROM listens WHERE NOT is_duplicate"
    ).fetchall()[0]

    if con.execute("SELECT count(*) FROM track_matches").fetchall()[0][0] or \
            con.execute("SELECT count(*) FROM mb_recordings").fetchall()[0][0]:
        names = ["navidrome match", "musicbrainz", "cover", "clip"]
        vals = con.execute("""
            SELECT avg((m.nd_song_id IS NOT NULL)::INT), avg((r.status = 'ok')::INT),
                   avg((c.path IS NOT NULL)::INT), avg((k.path IS NOT NULL)::INT)
            FROM listens l
            LEFT JOIN track_matches m USING (track_key)
            LEFT JOIN mb_recordings r ON r.mbid = l.recording_mbid
            LEFT JOIN covers c ON c.release_key = l.release_key
            LEFT JOIN clips k ON k.track_key = l.track_key
            WHERE NOT l.is_duplicate""").fetchall()[0]
        rep.enrichment = {n: v or 0.0 for n, v in zip(names, vals)}
        fuzzy = con.execute("SELECT count(*) FROM track_matches WHERE method = 'fuzzy'").fetchall()[0][0]
        if fuzzy:
            rep.warnings.append(f"{fuzzy:,} tracks matched to Navidrome by fuzzy title only; see table track_matches.")

    # Month buckets in the configured timezone, done in Python to avoid needing DuckDB's ICU extension.
    tz = cfg.tz
    counts: dict[str, dict[str, int]] = {}
    cur = con.execute("SELECT listened_at, origin FROM listens WHERE NOT is_duplicate ORDER BY listened_at")
    while batch := cur.fetchmany(50_000):
        for ts, origin in batch:
            m = ts.replace(tzinfo=UTC).astimezone(tz).strftime("%Y-%m")
            d = counts.setdefault(m, {})
            d[origin] = d.get(origin, 0) + 1
    first, last = min(counts), max(counts)
    y, mo = map(int, first.split("-"))
    months = []
    while f"{y:04d}-{mo:02d}" <= last:
        key = f"{y:04d}-{mo:02d}"
        months.append((key, counts.get(key, {})))
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    rep.months = months

    empty = [m for m, d in months if not d]
    if empty:
        rep.warnings.append(f"{len(empty)} month(s) with no listens: {', '.join(empty[:12])}{' …' if len(empty) > 12 else ''}")
    totals = [sum(d.values()) for _, d in months]
    if len(totals) >= 4:
        med = sorted(totals)[len(totals) // 2]
        this_month = datetime.now(tz).strftime("%Y-%m")
        thin = [m for (m, d) in months if d and m != this_month and sum(d.values()) < med * 0.2]
        if thin:
            rep.warnings.append(f"Unusually thin months (<20% of median): {', '.join(thin[:12])}")
    other = rep.by_origin.get("other", 0) / max(1, rep.total - rep.duplicates)
    if other > 0.2:
        rep.warnings.append(
            f"{other:.0%} of listens are origin 'other'. Check the client table and adjust origin_rules, then `rewind reclassify`."
        )
    if rep.missing_duration_share > 0.3:
        rep.warnings.append(
            f"{rep.missing_duration_share:.0%} of listens have no duration; minutes will be estimated until `rewind enrich` runs."
        )
    return rep


def month_chart(months: list[tuple[str, dict[str, int]]], width: int = 48) -> list[str]:
    peak = max((sum(d.values()) for _, d in months), default=0) or 1
    lines = []
    for m, d in months:
        total = sum(d.values())
        bar = ""
        for origin in ("spotify", "navidrome", "other"):
            bar += BAR[origin] * round(d.get(origin, 0) / peak * width)
        detail = " ".join(f"{o[0].upper()}{d[o]}" for o in ("spotify", "navidrome", "other") if d.get(o))
        lines.append(f"{m} │{bar:<{width}} {total:>6}  {detail}")
    return lines
