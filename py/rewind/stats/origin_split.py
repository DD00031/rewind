"""origin split: Spotify vs Navidrome vs other, by month."""

from collections import Counter

from rewind.config.stats_schema import OriginMonth, OriginSplit
from rewind.stats.context import Context

KEY = "origin_split"
REQUIRES = ("listens",)


def compute(ctx: Context) -> OriginSplit:
    per: dict[str, Counter] = {m: Counter() for m in ctx.months()}
    for x in ctx.listens:
        per[x.local.strftime("%Y-%m")][x.origin] += 1
    totals = Counter(x.origin for x in ctx.listens)
    return OriginSplit(
        totals={o: totals.get(o, 0) for o in ("spotify", "navidrome", "other")},
        months=[OriginMonth(month=m, spotify=c["spotify"], navidrome=c["navidrome"], other=c["other"])
                for m, c in per.items()],
    )
