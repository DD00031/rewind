"""firsts: first listen of the range, first listen of the #1 track."""

from rewind.config.stats_schema import Firsts, TimedTrack
from rewind.stats.context import Context, aggregate, ranked

KEY = "firsts"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Firsts:
    ls = ctx.listens
    plays = aggregate(ls, lambda x: x.track_key)

    def timed(x):
        p, ms = plays[x.track_key]
        return TimedTrack(track=ctx.track_ref(x.track_key, p, ms), at=x.local)

    top_key = ranked(plays, 1)[0][0]
    first_top = next(x for x in ls if x.track_key == top_key)
    return Firsts(first_listen=timed(ls[0]), top_track_first_listen=timed(first_top))
