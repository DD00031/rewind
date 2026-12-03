"""time capsule (all history up to the range end): season tops, yearly top 5, lost & found,
ride-or-die, then vs now."""

from collections import defaultdict
from datetime import timedelta

from rewind.config.stats_schema import LostTrack, TimeCapsule, YearTops
from rewind.stats.context import L, Context, aggregate, ranked, season_of
from rewind.stats.seasons import period_top

KEY = "time_capsule"
REQUIRES = ("listens", "multi_year")
RIDE_OR_DIE_TOP = 20


def season_label(x: L) -> tuple[tuple[int, int], str]:
    y, m = x.local.year, x.local.month
    s = season_of(m)
    if s == "winter":
        start = y if m == 12 else y - 1
        return (start, 0), f"winter {start}/{(start + 1) % 100:02d}"
    order = {"spring": 1, "summer": 2, "autumn": 3}[s]
    return (y, order), f"{s} {y}"


def compute(ctx: Context) -> TimeCapsule:
    hist = ctx.history
    by_season: dict[tuple, tuple[str, list[L]]] = {}
    by_year: dict[int, list[L]] = defaultdict(list)
    by_quarter: dict[tuple, list[L]] = defaultdict(list)
    for x in hist:
        by_quarter[(x.local.year, (x.local.month - 1) // 3 + 1)].append(x)
        k, label = season_label(x)
        by_season.setdefault(k, (label, []))[1].append(x)
        by_year[x.local.year].append(x)

    def year_tops(y: int, n: int = 5) -> YearTops:
        ls = by_year[y]
        return YearTops(
            year=y, plays=len(ls),
            tracks=[ctx.track_ref(*t) for t in ranked(aggregate(ls, lambda x: x.track_key), n)],
            artists=[ctx.artist_ref(*a) for a in ranked(aggregate(ls, lambda x: x.artist_key), n)],
        )

    years = sorted(by_year)

    # Ride or die: in the top 20 of every year.
    top_tracks = [set(k for k, *_ in ranked(aggregate(by_year[y], lambda x: x.track_key), RIDE_OR_DIE_TOP)) for y in years]
    top_artists = [set(k for k, *_ in ranked(aggregate(by_year[y], lambda x: x.artist_key), RIDE_OR_DIE_TOP)) for y in years]
    all_tracks = aggregate(hist, lambda x: x.track_key)
    all_artists = aggregate(hist, lambda x: x.artist_key)
    rod_t = set.intersection(*top_tracks) if len(years) >= 2 else set()
    rod_a = set.intersection(*top_artists) if len(years) >= 2 else set()

    # Lost & found: played a lot before the last 12 months, not at all within them.
    cutoff = ctx.end - timedelta(days=365)
    past = aggregate((x for x in hist if x.day <= cutoff), lambda x: x.track_key)
    recent = {x.track_key for x in hist if x.day > cutoff}
    last_played: dict[str, object] = {}
    for x in hist:
        last_played[x.track_key] = x.day
    lost = [(k, p, ms) for k, p, ms in ranked(past)
            if k not in recent and p >= ctx.cfg.stats.lost_and_found_min_plays][:10]

    return TimeCapsule(
        from_year=years[0],
        season_tops=[period_top(ctx, label, ls) for _, (label, ls) in sorted(by_season.items())],
        quarter_tops=[period_top(ctx, f"Q{q} {y}", ls) for (y, q), ls in sorted(by_quarter.items())],
        years=[year_tops(y) for y in years],
        lost_and_found=[LostTrack(track=ctx.track_ref(k, p, ms), last_played=last_played[k]) for k, p, ms in lost],
        ride_or_die_tracks=[ctx.track_ref(k, *all_tracks[k]) for k, *_ in ranked({k: all_tracks[k] for k in rod_t})],
        ride_or_die_artists=[ctx.artist_ref(k, *all_artists[k]) for k, *_ in ranked({k: all_artists[k] for k in rod_a})],
        then=year_tops(years[0]),
        now=year_tops(years[-1]),
    )
