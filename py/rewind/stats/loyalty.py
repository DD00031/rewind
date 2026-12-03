"""loyalty: repeat ratio, top-5 artist share, artist streaks (consecutive days)."""

from collections import defaultdict
from datetime import timedelta

from rewind.config.stats_schema import Loyalty, Streak
from rewind.stats.context import Context, aggregate, ranked

KEY = "loyalty"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Loyalty:
    ls = ctx.listens
    n = len(ls)
    artists = aggregate(ls, lambda x: x.artist_key)
    top5 = sum(p for _, p, _ in ranked(artists, 5))

    days: dict[str, set] = defaultdict(set)
    for x in ls:
        days[x.artist_key].add(x.day)
    streaks = []
    one = timedelta(days=1)
    for key, ds in days.items():
        best = (0, None, None)
        for d in ds:
            if d - one in ds:
                continue  # not the start of a run
            end = d
            while end + one in ds:
                end += one
            length = (end - d).days + 1
            if length > best[0] or (length == best[0] and d > best[1]):
                best = (length, d, end)
        if best[0] >= 2:
            streaks.append((best[0], key, best[1], best[2]))
    streaks.sort(key=lambda s: (-s[0], -artists[s[1]][0]))
    return Loyalty(
        repeat_ratio=round(1 - len({x.track_key for x in ls}) / n, 4),
        top5_artist_share=round(top5 / n, 4),
        album_completion=None,  # needs tracklists from enrichment
        artist_streaks=[Streak(artist=ctx.artist_ref(k, 0, 0).artist, days=d, start=s, end=e)
                        for d, k, s, e in streaks[:10]],
    )
