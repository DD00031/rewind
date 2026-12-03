"""tops: artists, tracks, albums (genres once enrichment exists)."""

from rewind.config.stats_schema import Tops
from rewind.stats.context import Context, aggregate, ranked

KEY = "tops"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Tops:
    n = ctx.cfg.stats.top_n
    ls = ctx.listens
    return Tops(
        tracks=[ctx.track_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.track_key), n)],
        artists=[ctx.artist_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.artist_key), n)],
        albums=[ctx.album_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.release_key), n)],
        genres=None,
    )
