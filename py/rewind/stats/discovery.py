"""discovery: artists first heard in this range and how much they were played."""

from rewind.config.stats_schema import Discovery
from rewind.stats.context import Context, aggregate, ranked

KEY = "discovery"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Discovery:
    before = {x.artist_key for x in ctx.history if x.day < ctx.start}
    ls = ctx.listens
    artists = aggregate(ls, lambda x: x.artist_key)
    new = {k: v for k, v in artists.items() if k not in before}
    new_plays = sum(v[0] for v in new.values())
    reliable = "history" in ctx.capabilities
    if not reliable:
        ctx.warnings.append(
            f"discovery: only {ctx.history_before_days} day(s) of history before {ctx.start}; "
            "'new artists' are unreliable (slides skip it)."
        )
    top = ranked(new, 10)
    return Discovery(
        reliable=reliable,
        new_artists=len(new),
        new_artist_share_of_artists=round(len(new) / max(1, len(artists)), 4),
        new_artist_share_of_plays=round(new_plays / max(1, len(ls)), 4),
        biggest=ctx.artist_ref(*top[0]) if top else None,
        top_new=[ctx.artist_ref(*t) for t in top],
    )
