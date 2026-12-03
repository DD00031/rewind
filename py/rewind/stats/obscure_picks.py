"""obscure picks: tracks you played a lot that few ListenBrainz users have ever played."""

import math

from rewind.config.stats_schema import ObscurePick
from rewind.stats.context import Context, aggregate

KEY = "obscure_picks"
REQUIRES = ("listens", "popularity")
MIN_PLAYS = 5
MAX_LISTENERS = 2000


def compute(ctx: Context) -> list[ObscurePick] | None:
    plays = aggregate(ctx.listens, lambda x: x.track_key)
    mbid = {}
    for x in ctx.listens:
        if x.recording_mbid and x.recording_mbid in ctx.popularity:
            mbid[x.track_key] = x.recording_mbid
    cands = []
    for k, (p, ms) in plays.items():
        m = mbid.get(k)
        if not m or p < MIN_PLAYS:
            continue
        gp, users = ctx.popularity[m]
        if users and users <= MAX_LISTENERS:
            cands.append((p / math.log(users + 2), k, p, ms, gp, users))
    cands.sort(reverse=True)
    picks = [ObscurePick(track=ctx.track_ref(k, p, ms), listeners=u, global_plays=gp) for _, k, p, ms, gp, u in cands[:5]]
    return picks or None
