"""tops: artists, tracks, albums, genres (genres need enrichment)."""

from rewind.config.stats_schema import GenreRef, Tops
from rewind.stats.context import Context, aggregate, ranked

KEY = "tops"
REQUIRES = ("listens",)


def compute(ctx: Context) -> Tops:
    n = ctx.cfg.stats.top_n
    ls = ctx.listens
    genres = aggregate(ls, lambda x: x.genre) if "genres" in ctx.capabilities else None
    return Tops(
        tracks=[ctx.track_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.track_key), n)],
        artists=[ctx.artist_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.artist_key), n)],
        albums=[ctx.album_ref(k, p, ms) for k, p, ms in ranked(aggregate(ls, lambda x: x.release_key), n)],
        genres=[GenreRef(genre=k, plays=p, minutes=round(ms / 60000, 1))
                for k, p, ms in ranked(genres, n)] if genres is not None else None,
        genre_count=len(genres) if genres is not None else None,
    )
