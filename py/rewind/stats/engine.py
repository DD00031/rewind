"""Run all stat families for a range and write stats.json."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, date, datetime
from pathlib import Path

from rewind.config.settings import Config
from rewind.config.stats_schema import ClipInfo, Meta, Stats
from rewind.stats import (
    audio_twin, book, discovery, eras, firsts, habits, journey, listening_age, loyalty, mood_energy, obscure_picks,
    origin_split, seasons, sound_status, time_capsule, tops, totals,
)
from rewind.stats.context import Context, load_context
from rewind.store.db import Store

FAMILIES = [totals, tops, firsts, journey, habits, loyalty, discovery, listening_age,
            origin_split, seasons, time_capsule, sound_status, eras, book, audio_twin, obscure_picks,
            mood_energy]

REASONS = {
    "listens": "no listens in range",
    "multi_year": "needs at least two years of history",
    "release_years": "needs release years (run `rewind enrich`)",
    "genres": "needs genres (run `rewind enrich`)",
    "tracklists": "needs Navidrome tracklists (run `rewind enrich`)",
    "similar_users": "needs ListenBrainz similar users (run `rewind enrich`)",
    "popularity": "needs ListenBrainz popularity data (run `rewind enrich`)",
    "audio_features": "needs audio analysis (run `rewind ai --only analysis`)",
}


def run_families(ctx: Context) -> tuple[dict, dict[str, str]]:
    skipped: dict[str, str] = {}
    for fam in FAMILIES:
        missing = [r for r in fam.REQUIRES
                   if (r[7:] not in ctx.results if r.startswith("result:") else r not in ctx.capabilities)]
        if missing:
            skipped[fam.KEY] = "; ".join(
                f"needs {m[7:]}" if m.startswith("result:") else REASONS.get(m, f"needs {m}") for m in missing)
            continue
        out = fam.compute(ctx)
        if out is None:
            skipped[fam.KEY] = "not enough data"
        else:
            ctx.results[fam.KEY] = out
    return ctx.results, skipped


def resolve_range(cfg: Config, store: Store, year: int | None, all_time: bool) -> tuple[date, date, str, int | None]:
    if all_time:
        lo, hi = store.con.execute(
            "SELECT min(listened_at), max(listened_at) FROM listens WHERE NOT is_duplicate").fetchall()[0]
        if lo is None:
            raise ValueError("no listens stored")
        tz = cfg.tz
        return (lo.replace(tzinfo=UTC).astimezone(tz).date(), hi.replace(tzinfo=UTC).astimezone(tz).date(),
                "all-time", None)
    if year is None and cfg.range is not None:
        r = cfg.range
        label = str(r.from_.year) if (r.from_.year == r.to.year and r.from_ == date(r.from_.year, 1, 1)
                                      and r.to == date(r.to.year, 12, 31)) else f"{r.from_}_{r.to}"
        return r.from_, r.to, label, r.from_.year if r.from_.year == r.to.year else None
    year = year or datetime.now(cfg.tz).year
    return date(year, 1, 1), date(year, 12, 31), str(year), year


def compute_stats(store: Store, cfg: Config, year: int | None = None, all_time: bool = False) -> Stats:
    start, end, label, yr = resolve_range(cfg, store, year, all_time)
    ctx = load_context(store, cfg, start, end, label, yr)
    results, skipped = run_families(ctx)
    est = sum(x.estimated for x in ctx.listens) / max(1, len(ctx.listens))
    if est > 0.05:
        ctx.warnings.append(f"{est:.0%} of listens use the average track length; minutes are partly estimated.")
    meta = Meta(
        label=label, year=yr, range_from=start, range_to=end, timezone=cfg.timezone,
        generated_at=datetime.now(UTC), history_from=ctx.history[0].day if ctx.history else None,
        listens=len(ctx.listens), duplicates_excluded=ctx.duplicates_excluded,
        estimated_duration_share=round(est, 4),
    )
    palette = _year_palette(results.get("tops"))
    clips = {f"media/clips/{name}": ClipInfo(bpm=ctx.clip_beats[name][0], beats=ctx.clip_beats[name][1],
                                                duration=ctx.clip_beats[name][2])
             for kind, name in sorted(ctx.media_used) if kind == "clips" and name in ctx.clip_beats}
    stats = Stats(meta=meta, skipped=skipped, warnings=ctx.warnings, palette=palette, clips=clips, **results)
    from rewind.ai.results import attach

    attach(store, stats)  # captions, voice and art from `rewind ai`, if made for these same numbers
    stats._media = sorted(ctx.media_used | ai_media(stats))  # files write_stats copies next to stats.json
    return stats


def ai_media(stats: Stats) -> set[tuple[str, str]]:
    """("voice" | "art", file name) for the AI media stats.json references."""
    out = set()
    if stats.ai:
        for src in [v.src for v in stats.ai.voice.values()] + list(stats.ai.art.values()):
            parts = src.split("/", 2)  # media/<kind>/<name>
            if len(parts) == 3 and parts[0] == "media":
                out.add((parts[1], parts[2]))
    return out


def _year_palette(tops) -> list[str] | None:
    if not tops:
        return None
    colours: list[str] = []
    for a in tops.albums[:10]:
        for c in (a.palette or [])[:2]:
            if c not in colours:
                colours.append(c)
    return colours[:5] or None


def write_stats(stats: Stats, out_dir: Path, media_dir: Path | None = None) -> Path:
    """Write out/<label>/stats.json and copy the media it references into out/<label>/media."""
    folder = out_dir / stats.meta.label
    folder.mkdir(parents=True, exist_ok=True)
    for kind, name in getattr(stats, "_media", []) or []:
        if media_dir is None:
            break
        src, dest = media_dir / kind / name, folder / "media" / kind / name
        if src.is_file() and (not dest.exists() or dest.stat().st_size != src.stat().st_size):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    path = folder / "stats.json"
    path.write_text(stats.model_dump_json(indent=2), encoding="utf-8")
    return path


def write_schema(path: Path) -> Path:
    from rewind.config.stats_schema import json_schema

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_schema(), indent=2) + "\n", encoding="utf-8")
    return path
