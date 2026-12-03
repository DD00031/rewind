"""audio twin: the ListenBrainz user most similar to you (from enrich), and one of their top tracks."""

from rewind.config.stats_schema import AudioTwin, TwinTrack
from rewind.enrich.listenbrainz_social import twin_key
from rewind.ingest.parse import normalize
from rewind.stats.context import Context

KEY = "audio_twin"
REQUIRES = ("listens", "similar_users")


def compute(ctx: Context) -> AudioTwin | None:
    similar = ctx.lb_cache.get("similar_users") or []
    if not similar:
        return None
    twin = similar[0]
    name = twin.get("user_name")
    current = ctx.lb_cache.get("twin_fetched_year") == (ctx.year or 0)
    recs = (ctx.lb_cache.get(twin_key(name, "this_year")) if current else None) or \
        ctx.lb_cache.get(twin_key(name, "all_time")) or []
    mine = {normalize(a.artist) for a in (ctx.results.get("tops").artists if ctx.results.get("tops") else [])}
    shared = list(dict.fromkeys(r.get("artist_name") for r in recs if normalize(r.get("artist_name")) in mine))
    # Prefer a track you don't already know: a twin's tip, not a mirror.
    known = {normalize(t.track) for t in (ctx.results["tops"].tracks if ctx.results.get("tops") else [])}
    pick = next((r for r in recs if normalize(r.get("track_name")) not in known), recs[0] if recs else None)
    return AudioTwin(
        user_name=name, similarity=round(float(twin.get("similarity") or 0), 4),
        top_track=TwinTrack(track=pick["track_name"], artist=pick["artist_name"], plays=int(pick.get("listen_count") or 0))
        if pick else None,
        shared_artists=[a for a in shared if a][:5],
    )
