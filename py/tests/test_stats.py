import json
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import jsonschema

from rewind.config.settings import DateRange
from rewind.config.stats_schema import Stats, json_schema
from rewind.ingest.listenbrainz_export import iter_export
from rewind.ingest.parse import parse_listen
from rewind.stats.engine import compute_stats, write_stats
from rewind.store.dedup import run_dedup
from rewind.synthetic import generate, write_export_zip

from conftest import listen

AMS = ZoneInfo("Europe/Amsterdam")


def ts(y, mo, d, h=12, mi=0, tz=AMS) -> int:
    return int(datetime(y, mo, d, h, mi, tzinfo=tz).timestamp())


def add(store, classifier, *ls):
    store.insert([parse_listen(l, "lb_export", classifier) for l in ls])
    run_dedup(store, 30)


def test_year_boundary_uses_configured_timezone(store, cfg, classifier):
    # 23:30 UTC on Dec 31 is already 00:30 on Jan 1 in Amsterdam.
    add(store, classifier,
        listen(int(datetime(2025, 12, 31, 23, 30, tzinfo=UTC).timestamp()), track="NewYear", duration_ms=120000),
        listen(int(datetime(2025, 12, 31, 22, 30, tzinfo=UTC).timestamp()), track="OldYear"),
        listen(int(datetime(2026, 12, 31, 23, 30, tzinfo=UTC).timestamp()), track="NextYear"))
    s = compute_stats(store, cfg, year=2026)
    assert s.totals.plays == 1
    assert s.firsts.first_listen.track.track == "NewYear"
    assert s.firsts.first_listen.at.hour == 0
    assert s.totals.minutes == 2.0
    assert s.habits.heatmap[3][0] == 1  # Thursday 2026-01-01, 00h local

    cfg.timezone = "UTC"
    assert compute_stats(store, cfg, year=2026).totals.plays == 1  # now it's the 2026-12-31 one
    assert compute_stats(store, cfg, year=2026).firsts.first_listen.track.track == "NextYear"


def test_tops_minutes_and_duplicates(store, cfg, classifier):
    add(store, classifier,
        listen(ts(2026, 3, 1), artist="A", track="x", duration_ms=60000),
        listen(ts(2026, 3, 1) + 10, artist="A", track="x", duration_ms=60000),  # duplicate scrobble
        listen(ts(2026, 3, 2), artist="A feat. Z", track="y", duration_ms=60000),
        listen(ts(2026, 3, 3), artist="B", track="z", duration_ms=60000),
        listen(ts(2026, 3, 4), artist="A", track="x", duration_ms=60000))
    s = compute_stats(store, cfg, year=2026)
    assert s.meta.duplicates_excluded == 1
    assert s.totals.plays == 4 and s.totals.unique_artists == 2
    assert [(a.artist, a.plays) for a in s.tops.artists] == [("A", 3), ("B", 1)]
    assert (s.tops.tracks[0].track, s.tops.tracks[0].plays, s.tops.tracks[0].minutes) == ("x", 2, 2.0)
    assert s.loyalty.artist_streaks[0].artist == "A" and s.loyalty.artist_streaks[0].days == 2
    assert s.meta.estimated_duration_share == 0
    assert "time_capsule" in s.skipped  # single year of data


def test_custom_range(store, cfg, classifier):
    add(store, classifier, listen(ts(2026, 6, 1)), listen(ts(2026, 7, 1), track="later"))
    cfg.range = DateRange(**{"from": date(2026, 6, 1), "to": date(2026, 6, 30)})
    s = compute_stats(store, cfg)
    assert s.meta.label == "2026-06-01_2026-06-30" and s.totals.plays == 1
    assert s.journey.months == ["2026-06"]


def test_empty_year_skips_everything(store, cfg, classifier):
    add(store, classifier, listen(ts(2024, 6, 1)))
    s = compute_stats(store, cfg, year=2026)
    assert s.totals is None and s.skipped["totals"] == "no listens in range"


def test_end_to_end_synthetic_matches_schema(tmp_path, store, cfg, classifier):
    zip_path = write_export_zip(tmp_path / "e.zip", generate(date(2023, 1, 1), date(2026, 12, 31), per_day=6))
    for batch in iter_export(zip_path, classifier):
        store.insert(batch)
    assert run_dedup(store, 30) > 0
    s = compute_stats(store, cfg, year=2026)
    for fam in ("totals", "tops", "firsts", "journey", "habits", "loyalty", "discovery",
                "origin_split", "seasons", "time_capsule", "sound_status"):
        assert getattr(s, fam) is not None, (fam, s.skipped.get(fam))
    assert set(s.skipped) == {"listening_age", "audio_twin", "obscure_picks", "mood_energy"}  # need enrichment
    assert s.discovery.reliable
    assert sum(s.origin_split.totals.values()) == s.totals.plays
    assert sum(m.plays for m in s.seasons.months) == s.totals.plays
    assert sum(map(sum, s.habits.heatmap)) == s.totals.plays
    assert s.time_capsule.from_year == 2023 and s.time_capsule.now.year == 2026

    path = write_stats(s, cfg.out_dir)
    data = json.loads(path.read_text())
    jsonschema.validate(data, json_schema())
    assert Stats.model_validate(data) == s

    all_time = compute_stats(store, cfg, all_time=True)
    assert all_time.meta.label == "all-time" and all_time.totals.plays > s.totals.plays


def test_enriched_families(tmp_path, store, cfg, classifier):
    from rewind.synthetic import fake_enrichment

    zip_path = write_export_zip(tmp_path / "e.zip", generate(date(2024, 1, 1), date(2026, 12, 31), per_day=6))
    for batch in iter_export(zip_path, classifier):
        store.insert(batch)
    run_dedup(store, 30)
    fake_enrichment(store, cfg, clips=False)
    s = compute_stats(store, cfg, year=2026)
    assert not s.skipped, s.skipped

    assert 1 <= len(s.eras) <= 5
    assert len({e.name for e in s.eras}) == len(s.eras)
    for a, b in zip(s.eras, s.eras[1:]):
        assert a.end < b.start
    assert s.book.title and len(s.book.chapters) >= 1

    assert s.audio_twin.user_name == "quiet_fox_42" and 0 < s.audio_twin.similarity <= 1
    assert s.obscure_picks
    top = s.tops.artists[0]
    assert top.image and top.image.startswith("media/artists/") and top.cover  # photo, album art kept as well
    assert ("artists", top.image.rsplit("/", 1)[1]) in set(s._media)
    assert all(o.listeners <= 2000 and o.track.plays >= 5 for o in s.obscure_picks)

    qs = [q.period for q in s.time_capsule.quarter_tops]
    assert qs[0] == "Q1 2024" and qs[-1] == "Q4 2026" and len(qs) == 12
    jsonschema.validate(json.loads(write_stats(s, cfg.out_dir).read_text()), json_schema())
