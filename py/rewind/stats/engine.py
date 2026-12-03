"""Run all stat families for a range and write stats.json."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

from rewind.config.settings import Config
from rewind.config.stats_schema import Meta, Stats
from rewind.stats import (
    discovery, firsts, habits, journey, listening_age, loyalty, origin_split, seasons,
    sound_status, time_capsule, tops, totals,
)
from rewind.stats.context import Context, load_context
from rewind.store.db import Store

FAMILIES = [totals, tops, firsts, journey, habits, loyalty, discovery, listening_age,
            origin_split, seasons, time_capsule, sound_status]

REASONS = {
    "listens": "no listens in range",
    "multi_year": "needs at least two years of history",
    "release_years": "needs release years (run `rewind enrich`)",
    "genres": "needs genres (run `rewind enrich`)",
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
            skipped[fam.KEY] = REASONS.get(fam.REQUIRES[-1], "no data")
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
    return Stats(meta=meta, skipped=skipped, warnings=ctx.warnings, **results)


def write_stats(stats: Stats, out_dir: Path) -> Path:
    path = out_dir / stats.meta.label / "stats.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(stats.model_dump_json(indent=2), encoding="utf-8")
    return path


def write_schema(path: Path) -> Path:
    from rewind.config.stats_schema import json_schema

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_schema(), indent=2) + "\n", encoding="utf-8")
    return path
