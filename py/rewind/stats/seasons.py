"""seasons: top track and artist per (meteorological) season and per month."""

from collections import defaultdict

from rewind.config.stats_schema import PeriodTop, Seasons
from rewind.stats.context import L, Context, aggregate, ranked, season_of

KEY = "seasons"
REQUIRES = ("listens",)
SEASON_ORDER = ["winter", "spring", "summer", "autumn"]


def period_top(ctx: Context, period: str, ls: list[L]) -> PeriodTop:
    t = ranked(aggregate(ls, lambda x: x.track_key), 1)
    a = ranked(aggregate(ls, lambda x: x.artist_key), 1)
    return PeriodTop(period=period, plays=len(ls),
                     track=ctx.track_ref(*t[0]) if t else None,
                     artist=ctx.artist_ref(*a[0]) if a else None)


def compute(ctx: Context) -> Seasons:
    by_season: dict[str, list[L]] = defaultdict(list)
    by_month: dict[str, list[L]] = defaultdict(list)
    for x in ctx.listens:
        by_season[season_of(x.local.month)].append(x)
        by_month[x.local.strftime("%Y-%m")].append(x)
    return Seasons(
        seasons=[period_top(ctx, s, by_season[s]) for s in SEASON_ORDER if by_season.get(s)],
        months=[period_top(ctx, m, by_month[m]) for m in ctx.months() if by_month.get(m)],
    )
