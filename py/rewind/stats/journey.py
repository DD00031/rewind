"""journey: monthly plays of the #1 track and the top 5 artists."""

from rewind.config.stats_schema import Journey, Series
from rewind.stats.context import Context, aggregate, ranked

KEY = "journey"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Journey:
    ls = ctx.listens
    months = ctx.months()
    idx = {m: i for i, m in enumerate(months)}

    def series(pred) -> list[int]:
        v = [0] * len(months)
        for x in ls:
            if pred(x):
                v[idx[x.local.strftime("%Y-%m")]] += 1
        return v

    tk, tp, tms = ranked(aggregate(ls, lambda x: x.track_key), 1)[0]
    artists = ranked(aggregate(ls, lambda x: x.artist_key), 5)
    return Journey(
        months=months,
        top_track=ctx.track_ref(tk, tp, tms),
        top_track_plays=series(lambda x: x.track_key == tk),
        top_artists=[Series(label=ctx.artist_ref(k, p, ms).artist, values=series(lambda x, k=k: x.artist_key == k))
                     for k, p, ms in artists],
    )
