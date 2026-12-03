"""`rewind enrich`: MusicBrainz, Navidrome library + matching, covers, clips."""

from __future__ import annotations

from collections.abc import Callable

from rewind.config.settings import Config, secret
from rewind.enrich.artists import enrich_artist_images
from rewind.enrich.coverart import enrich_covers
from rewind.enrich.http import PoliteClient
from rewind.enrich.match import match_tracks
from rewind.enrich.musicbrainz import MusicBrainz, enrich_musicbrainz
from rewind.enrich.navidrome import Subsonic, sync_library
from rewind.media.clips import extract_clips, ffmpeg_path
from rewind.store.db import Store

STEPS = ("navidrome", "musicbrainz", "listenbrainz", "covers", "artists", "clips", "beats")


def navidrome_client(cfg: Config) -> Subsonic | None:
    nd = cfg.navidrome
    pw = secret("NAVIDROME_PASSWORD")
    if not (nd.url and nd.user and pw):
        return None
    return Subsonic(nd.url, nd.user, pw)


def run_enrich(store: Store, cfg: Config, only: set[str] | None = None, limit: int | None = None,
               log: Callable[[str], None] = print,
               progress: Callable[[str, int, int], None] | None = None) -> dict:
    steps = only or set(STEPS)
    report: dict = {}
    nd = navidrome_client(cfg)

    if "navidrome" in steps:
        if nd is None:
            log("navidrome: skipped (set navidrome.url/user in config.yaml and NAVIDROME_PASSWORD in .env)")
        else:
            n = sync_library(store, nd, progress=lambda k: progress and progress("library", k, 0))
            report["library_songs"] = n
            report["matches"] = match_tracks(store, cfg.navidrome.match_min_confidence)
            log(f"navidrome: {n:,} songs indexed; matches {report['matches']}")

    if "musicbrainz" in steps:
        if not cfg.musicbrainz.enabled:
            log("musicbrainz: disabled in config")
        else:
            mb = MusicBrainz(cfg.data_dir / "cache" / "mb", PoliteClient(1.0, contact=cfg.musicbrainz.contact))
            report["musicbrainz"] = enrich_musicbrainz(store, mb, limit=limit, progress=progress)
            log(f"musicbrainz: looked up {report['musicbrainz']}")

    if "listenbrainz" in steps:
        user = cfg.listenbrainz.user
        if not user:
            log("listenbrainz: skipped (set listenbrainz.user in config.yaml)")
        else:
            from rewind.enrich.listenbrainz_social import enrich_social
            from rewind.ingest.listenbrainz_api import LBClient

            client = LBClient(cfg.listenbrainz.base_url, secret("LISTENBRAINZ_TOKEN"))
            report["listenbrainz"] = enrich_social(store, client, user, progress=progress)
            log(f"listenbrainz: {report['listenbrainz']}")

    if "covers" in steps:
        caa = PoliteClient(0.2, contact=cfg.musicbrainz.contact) if cfg.coverart.enabled else None
        report["covers"] = enrich_covers(store, cfg.media_dir / "covers", caa, nd,
                                         limit=limit or cfg.coverart.limit, progress=progress)
        log(f"covers: {report['covers']}")

    if "artists" in steps:
        if not cfg.coverart.artists:
            log("artists: disabled in config (coverart.artists)")
        else:
            mb = web = None
            if cfg.musicbrainz.enabled:
                mb = MusicBrainz(cfg.data_dir / "cache" / "mb", PoliteClient(1.0, contact=cfg.musicbrainz.contact))
                web = PoliteClient(0.5, contact=cfg.musicbrainz.contact)
            report["artists"] = enrich_artist_images(store, cfg.media_dir / "artists", nd, mb, web,
                                                     limit=cfg.coverart.artist_limit, progress=progress)
            log(f"artists: {report['artists']}")

    if "clips" in steps:
        if not cfg.navidrome.clips:
            log("clips: disabled in config")
        elif not ffmpeg_path():
            log("clips: skipped (ffmpeg not found)")
        elif nd is None and not cfg.navidrome.music_root:
            log("clips: skipped (needs Navidrome or navidrome.music_root)")
        else:
            report["clips"] = extract_clips(store, cfg, cfg.media_dir / "clips", nd, progress=progress)
            log(f"clips: {report['clips']}")

    if "beats" in steps:
        if not ffmpeg_path():
            log("beats: skipped (ffmpeg not found)")
        else:
            from rewind.media.beats import analyze_clips

            report["beats"] = analyze_clips(store, cfg.media_dir / "clips", progress=progress)
            log(f"beats: {report['beats']}")
    return report
