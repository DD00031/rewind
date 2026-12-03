"""rewind command line."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from rewind.config.settings import CONFIG_TEMPLATE, ENV_TEMPLATE, Config, load_config, secret

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Self-hosted, Wrapped-style year in music.")
console = Console()
ConfigOpt = Annotated[Path, typer.Option("--config", "-c", help="Path to config.yaml")]


def _cfg(path: Path) -> Config:
    try:
        return load_config(path)
    except Exception as e:  # pydantic / yaml errors
        console.print(f"[red]Config error in {path}:[/red] {e}")
        raise typer.Exit(2) from e


def _store(cfg: Config):
    from rewind.store.db import Store

    return Store(cfg.db_path)


@app.command()
def init(directory: Annotated[Path, typer.Argument()] = Path(".")):
    """Write config.yaml and a .env template (existing files are left alone)."""
    for name, body in (("config.yaml", CONFIG_TEMPLATE), (".env", ENV_TEMPLATE)):
        p = directory / name
        if p.exists():
            console.print(f"[yellow]exists[/yellow] {p}")
        else:
            p.write_text(body, encoding="utf-8")
            console.print(f"[green]wrote[/green] {p}")


@app.command()
def ingest(
    api: Annotated[bool, typer.Option("--api", help="Sync from the ListenBrainz API")] = False,
    export: Annotated[Path | None, typer.Option("--export", help="ListenBrainz export ZIP")] = None,
    config: ConfigOpt = Path("config.yaml"),
):
    """Import listens (API and/or export ZIP), then re-run dedup."""
    from rewind.store.dedup import run_dedup
    from rewind.store.origin import OriginClassifier

    if not api and not export:
        console.print("Pass --api and/or --export PATH.")
        raise typer.Exit(2)
    cfg = _cfg(config)
    classifier = OriginClassifier(cfg.origin_rules)
    with _store(cfg) as store:
        if export:
            _ingest_export(store, export, classifier)
        if api:
            _ingest_api(store, cfg, classifier)
        dups = run_dedup(store, cfg.dedup.window_seconds)
        console.print(f"stored {store.count():,} listens, {dups:,} marked as duplicates "
                      f"(±{cfg.dedup.window_seconds}s). Run `rewind doctor` to check coverage.")


def _ingest_export(store, path: Path, classifier) -> None:
    from rewind.ingest.listenbrainz_export import ExportFormatError, iter_export

    total = 0
    try:
        with console.status(f"reading {path.name}") as status:
            for batch in iter_export(path, classifier, on_file=lambda n: status.update(f"reading {n}")):
                total += store.insert(batch)
    except ExportFormatError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e
    console.print(f"export: {total:,} new listens")


def _ingest_api(store, cfg: Config, classifier) -> None:
    from rewind.ingest.listenbrainz_api import LBClient, sync

    user = cfg.listenbrainz.user
    if not user:
        console.print("[red]Set listenbrainz.user in config.yaml[/red]")
        raise typer.Exit(2)
    client = LBClient(cfg.listenbrainz.base_url, secret("LISTENBRAINZ_TOKEN"))
    with console.status("syncing ListenBrainz") as status:
        def progress(res, oldest):
            status.update(f"ListenBrainz: {res.fetched:,} fetched, {res.inserted:,} new, "
                          f"at {datetime.fromtimestamp(oldest, UTC):%Y-%m-%d}")
        res = sync(store, client, user, classifier, cfg.listenbrainz.page_size, progress)
    console.print(f"api: {res.fetched:,} fetched in {res.pages} pages, {res.inserted:,} new")


@app.command()
def enrich(
    only: Annotated[str | None, typer.Option(help="Comma list: navidrome,musicbrainz,covers,clips")] = None,
    limit: Annotated[int | None, typer.Option(help="At most N lookups per step (testing)")] = None,
    config: ConfigOpt = Path("config.yaml"),
):
    """Add genres, release years, durations, cover art and audio clips. Cached; safe to re-run."""
    from rewind.enrich.run import STEPS, run_enrich

    steps = set(only.split(",")) if only else None
    if steps and not steps <= set(STEPS):
        console.print(f"[red]unknown step(s): {', '.join(steps - set(STEPS))}[/red]")
        raise typer.Exit(2)
    cfg = _cfg(config)
    with _store(cfg) as store, console.status("enriching") as status:
        def progress(step, i, n):
            status.update(f"{step}: {i:,}/{n:,}" + (f"  (~{(n - i) // 60} min left)" if step in ("recordings", "artists") else "")
                          if n else f"{step}: {i:,}")
        run_enrich(store, cfg, steps, limit, log=lambda m: console.print(m), progress=progress)


@app.command()
def dedup(config: ConfigOpt = Path("config.yaml")):
    """Recompute duplicate flags (e.g. after changing dedup.window_seconds)."""
    from rewind.store.dedup import run_dedup

    cfg = _cfg(config)
    with _store(cfg) as store:
        n = run_dedup(store, cfg.dedup.window_seconds)
    console.print(f"{n:,} duplicates (±{cfg.dedup.window_seconds}s)")


@app.command()
def reclassify(config: ConfigOpt = Path("config.yaml")):
    """Re-apply origin_rules to all stored listens."""
    from rewind.store.dedup import reclassify as run

    cfg = _cfg(config)
    with _store(cfg) as store:
        counts = run(store, cfg)
    console.print(counts)


@app.command()
def doctor(config: ConfigOpt = Path("config.yaml")):
    """Coverage per month and origin, client breakdown, warnings."""
    from rewind.doctor import BAR, build_report, month_chart

    cfg = _cfg(config)
    with _store(cfg) as store:
        rep = build_report(store, cfg)
    if rep.total:
        console.print(f"[bold]{rep.total:,}[/bold] listens stored, {rep.duplicates:,} duplicates "
                      f"({', '.join(f'{k}: {v:,}' for k, v in rep.by_source.items())})")
        console.print(f"origin: {', '.join(f'{k} {v:,}' for k, v in rep.by_origin.items())}   "
                      f"with MBID: {rep.mbid_share:.0%}   without duration: {rep.missing_duration_share:.0%}")
        t = Table("origin", "submission_client", "music_service", "listens", title="How origins were classified")
        for o, c, s, n in rep.clients:
            t.add_row(o, c, s, f"{n:,}")
        console.print(t)
        console.print(f"\nListens per month ({cfg.timezone})   " +
                      "  ".join(f"{v} {k}" for k, v in BAR.items()))
        for line in month_chart(rep.months):
            console.print(line, highlight=False)
        if rep.enrichment:
            console.print("\nEnrichment (share of plays): " + "   ".join(f"{k} {v:.0%}" for k, v in rep.enrichment.items()))
    for w in rep.warnings:
        console.print(f"[yellow]warning:[/yellow] {w}")


@app.command()
def stats(
    year: Annotated[int | None, typer.Option(help="Calendar year (default: config range or this year)")] = None,
    all_time: Annotated[bool, typer.Option("--all-time", help="Whole history -> out/all-time")] = False,
    config: ConfigOpt = Path("config.yaml"),
):
    """Compute stats.json for a year (and/or all time)."""
    from rewind.stats.engine import compute_stats, write_stats

    cfg = _cfg(config)
    with _store(cfg) as store:
        try:
            s = compute_stats(store, cfg, year=year, all_time=all_time)
        except ValueError as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1) from e
    path = write_stats(s, cfg.out_dir, cfg.media_dir)
    _print_summary(s)
    console.print(f"[green]wrote[/green] {path}")


def _print_summary(s) -> None:
    m = s.meta
    console.print(f"[bold]{m.label}[/bold] {m.range_from} → {m.range_to} ({m.timezone}): "
                  f"{m.listens:,} listens, {m.duplicates_excluded:,} duplicates excluded")
    if s.totals:
        console.print(f"  {s.totals.minutes:,.0f} minutes, {s.totals.unique_artists:,} artists, "
                      f"{s.totals.unique_tracks:,} tracks, music on {s.totals.days_with_music}/{s.totals.days_in_range} days")
    if s.tops and s.tops.artists:
        console.print(f"  #1 artist {s.tops.artists[0].artist}  ·  #1 track {s.tops.tracks[0].track} "
                      f"({s.tops.tracks[0].plays} plays)")
    if s.sound_status:
        console.print(f"  sound status: {s.sound_status.title}")
    for fam, why in s.skipped.items():
        console.print(f"  [yellow]skipped[/yellow] {fam}: {why}")
    for w in s.warnings:
        console.print(f"  [yellow]warning:[/yellow] {w}")


@app.command()
def schema(out: Annotated[Path, typer.Option()] = Path("schema/stats.schema.json")):
    """Write the stats.json JSON Schema (source for the generated TS types)."""
    from rewind.stats.engine import write_schema

    console.print(f"[green]wrote[/green] {write_schema(out)}")


@app.command()
def demo(
    directory: Annotated[Path, typer.Option(help="Where demo data/config go")] = Path("demo"),
    start: Annotated[str, typer.Option()] = "2023-01-01",
    end: Annotated[str | None, typer.Option(help="Default: today")] = None,
    per_day: Annotated[float, typer.Option()] = 25,
):
    """Generate a synthetic ListenBrainz export and run ingest → doctor → stats on it."""
    from rewind.synthetic import generate, write_export_zip

    directory.mkdir(parents=True, exist_ok=True)
    cfg_path = directory / "config.yaml"
    if not cfg_path.exists():
        cfg_path.write_text("timezone: Europe/Amsterdam\ndata_dir: data\nout_dir: out\n", encoding="utf-8")
    db = directory / "data" / "rewind.duckdb"
    if db.exists():
        db.unlink()
    s, e = date.fromisoformat(start), date.fromisoformat(end) if end else date.today()
    zip_path = write_export_zip(directory / "listenbrainz-export.zip", generate(s, e, per_day=per_day))
    console.print(f"[green]wrote[/green] synthetic export {zip_path}")
    ingest(api=False, export=zip_path, config=cfg_path)
    from rewind.synthetic import fake_enrichment

    cfg = _cfg(cfg_path)
    with _store(cfg) as store:
        console.print(f"demo enrichment (generated covers, synthesized clips): {fake_enrichment(store, cfg)}")
    doctor(config=cfg_path)
    stats(year=e.year, all_time=False, config=cfg_path)
    stats(year=None, all_time=True, config=cfg_path)


if __name__ == "__main__":
    app()
