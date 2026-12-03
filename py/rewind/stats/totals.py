"""totals: plays, minutes, uniques, top day, days with music."""

from datetime import timedelta

from rewind.config.stats_schema import DayStat, Totals
from rewind.stats.context import Context, aggregate, ranked

KEY = "totals"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Totals:
    ls = ctx.listens
    days = aggregate(ls, lambda x: x.day.isoformat())
    top = ranked(days, 1)
    return Totals(
        plays=len(ls),
        minutes=round(sum(x.ms for x in ls) / 60000, 1),
        unique_tracks=len({x.track_key for x in ls}),
        unique_artists=len({x.artist_key for x in ls}),
        unique_albums=len({x.release_key for x in ls if x.release_key}),
        days_with_music=len(days),
        days_in_range=(ctx.end - ctx.start + timedelta(days=1)).days,
        top_day=DayStat(date=top[0][0], plays=top[0][1], minutes=round(top[0][2] / 60000, 1)) if top else None,
    )
