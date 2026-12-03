"""Cut short audio clips with ffmpeg for the most played tracks (top N per year + all-time)."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from rewind.config.settings import Config
from rewind.stats.context import local_bounds_utc
from rewind.store.db import Store

CLIP_MS = 60_000  # default; config navidrome.clip_seconds


def clip_name(track_key: str) -> str:
    return hashlib.sha1(track_key.encode()).hexdigest()[:16] + ".m4a"


def ffmpeg_path() -> str | None:
    from rewind.tools import ffmpeg

    return ffmpeg()


def cut_clip(src: Path, dest: Path, duration_ms: int | None, clip_ms: int = CLIP_MS) -> int:
    """Cut `clip_ms` starting ~35% into the track (a rough guess at the chorus). Returns start ms."""
    ff = ffmpeg_path()
    if not ff:
        raise RuntimeError("ffmpeg not found on PATH")
    dur = duration_ms or 0
    start = 0 if dur < clip_ms + 10_000 else min(int(dur * 0.35), dur - clip_ms - 5_000)
    secs = clip_ms / 1000
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.m4a")
    subprocess.run(
        [ff, "-y", "-v", "error", "-ss", f"{start / 1000:.2f}", "-t", f"{secs:.2f}", "-i", str(src), "-vn",
         "-ac", "2", "-ar", "44100", "-c:a", "aac", "-b:a", "160k",
         "-af", f"afade=t=in:d=1,afade=t=out:st={secs - 2:.2f}:d=2", str(tmp)],
        check=True,
    )
    tmp.replace(dest)
    return start


def wanted_tracks(store: Store, cfg: Config, per_year: int = 20, all_time: int = 50) -> list[str]:
    con = store.con
    keys: list[str] = []
    sql = ("SELECT l.track_key FROM listens l JOIN track_matches m USING (track_key) "
           "WHERE NOT l.is_duplicate AND m.nd_song_id IS NOT NULL {where} "
           "GROUP BY 1 ORDER BY count(*) DESC LIMIT ?")
    keys += [r[0] for r in con.execute(sql.format(where=""), [all_time]).fetchall()]
    years = con.execute("SELECT DISTINCT year(listened_at) FROM listens").fetchall()
    from datetime import date
    for (y,) in years:
        lo, hi = local_bounds_utc(cfg, date(y, 1, 1), date(y, 12, 31))
        keys += [r[0] for r in con.execute(sql.format(where="AND listened_at >= ? AND listened_at < ?"),
                                           [lo, hi, per_year]).fetchall()]
    return list(dict.fromkeys(keys))


def extract_clips(store: Store, cfg: Config, clips_dir: Path, navidrome=None,
                  progress: Callable[[str, int, int], None] | None = None) -> dict[str, int]:
    con = store.con
    clip_ms = cfg.navidrome.clip_seconds * 1000
    # Clips of another length (the setting changed) are cut again; a track shorter than the clip has a
    # shorter clip, which counts as done.
    done = {r[0] for r in con.execute(
        "SELECT c.track_key FROM clips c LEFT JOIN track_matches m USING (track_key) LEFT JOIN nd_songs s ON s.id = m.nd_song_id "
        "WHERE c.duration_ms = ? OR (s.duration_ms IS NOT NULL AND c.duration_ms >= s.duration_ms - 1000)", [clip_ms]).fetchall()}
    todo = [k for k in wanted_tracks(store, cfg) if k not in done]
    root = cfg.navidrome.music_root
    tmp_dir = cfg.data_dir / "cache" / "audio"
    got = {"file": 0, "download": 0, "failed": 0}
    for i, tkey in enumerate(todo):
        if progress:
            progress("clips", i, len(todo))
        sid, path, dur, suffix = con.execute(
            "SELECT s.id, s.path, s.duration_ms, s.suffix FROM track_matches m JOIN nd_songs s ON s.id = m.nd_song_id "
            "WHERE m.track_key = ?", [tkey]).fetchall()[0]
        dest = clips_dir / clip_name(tkey)
        src, how, tmp = None, None, None
        if root and path and (Path(root) / path).is_file():
            src, how = Path(root) / path, "file"
        elif navidrome is not None:
            tmp = tmp_dir / f"{sid}.{suffix or 'audio'}"
            try:
                src, how = navidrome.download(sid, tmp), "download"
            except Exception:
                src = None
        if src is None:
            got["failed"] += 1
            continue
        try:
            length = min(clip_ms, dur) if dur and dur > 15_000 else clip_ms
            start = cut_clip(src, dest, dur, length)
            # INSERT OR REPLACE drops the old row's beats, so `beats` analyses the new clip.
            con.execute("INSERT OR REPLACE INTO clips (track_key, path, start_ms, duration_ms) VALUES (?, ?, ?, ?)", [tkey, dest.name, start, length])
            got[how] += 1
        except (subprocess.CalledProcessError, RuntimeError):
            got["failed"] += 1
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()
    return got
