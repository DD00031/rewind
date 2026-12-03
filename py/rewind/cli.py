"""rewind command line."""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from rewind.config.settings import CONFIG_TEMPLATE, ENV_TEMPLATE, Config, load_config, secret

# Windows consoles/pipes often default to cp1252, which can't print the doctor's bar chart.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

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
def setup(
    renderer: Annotated[bool, typer.Option("--renderer/--no-renderer", help="Install the video renderer's packages now")] = True,
    models: Annotated[bool, typer.Option("--models", help="Also download the narration voice and the audio-analysis model")] = False,
    config: ConfigOpt = Path("config.yaml"),
):
    """Check what's installed and get the rest ready (the installer runs this)."""
    import importlib.util

    from rewind import tools

    cfg = _cfg(config)
    has = lambda mod: importlib.util.find_spec(mod) is not None  # noqa: E731
    rows: list[tuple[str, bool, str]] = []
    ff = tools.ffmpeg()
    rows.append(("ffmpeg (clips, beats)", bool(ff), ff or "missing: reinstall with the `video` extra or install ffmpeg"))
    node = tools.node()
    rows.append(("Node.js (video)", bool(node), f"{node[1]}: {node[0]}" if node else
                 "missing: reinstall with the `video` extra or install Node.js 18+"))
    if node and renderer:
        from rewind.render import RenderError, ensure_browser, web_project

        try:
            proj = web_project(lambda m: console.print(m, highlight=False))
            ensure_browser(lambda m: console.print(m, highlight=False))
            rows.append(("Video renderer", True, str(proj)))
        except RenderError as e:
            rows.append(("Video renderer", False, str(e)))
    rows.append(("Beat detection", True, "librosa" if has("librosa") else "built-in (add the `audio` extra for librosa)"))
    rows.append(("Narration voice", has("kokoro_onnx"), "Kokoro" if has("kokoro_onnx") else "off: needs the `tts` extra"))
    if has("torch"):
        from rewind.ai import device

        d = device.select(cfg.ai.device)
        rows.append(("Local AI models", True, f"{d.kind}: {d.name}"))
    else:
        rows.append(("Local AI models", False, "off: needs the `ai` extra (PyTorch, a few GB)"))
    if cfg.ai.llm.provider != "none":
        from rewind.ai.llm import LLM

        ok, msg = LLM(cfg.ai.llm, api_key=secret("REWIND_LLM_API_KEY")).available()
        rows.append(("Language model", ok, msg if ok else f"{msg} (optional: see the README's Local AI section)"))

    if models:
        if has("kokoro_onnx"):
            from rewind.ai.tts import fetch_models, model_dir

            fetch_models(model_dir(), lambda m: console.print(m, highlight=False))
            rows.append(("Voice model", True, str(model_dir())))
        if has("transformers") and cfg.ai.audio_analysis.engine == "librosa+clap":
            from rewind.ai.audio_analysis import load_clap

            console.print("downloading the audio-analysis model (CLAP, ~600 MB, once)…")
            ok = load_clap(cfg.ai.audio_analysis.engine, cfg.ai.device, lambda m: console.print(m, highlight=False)) is not None
            rows.append(("Audio-analysis model", ok, "CLAP" if ok else "couldn't load CLAP"))

    t = Table(show_header=False, box=None, pad_edge=False)
    for name, ok, detail in rows:
        t.add_row("[green]✓[/green]" if ok else "[yellow]–[/yellow]", name, detail)
    console.print(t)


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
    only: Annotated[str | None, typer.Option(help="Comma list: navidrome,musicbrainz,listenbrainz,covers,clips,beats")] = None,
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

presets_app = typer.Typer(no_args_is_help=True, help="List, show and validate presets.")
app.add_typer(presets_app, name="presets")


@presets_app.command("list")
def presets_list():
    from rewind.config import presets as P

    for name, path in P.find_files().items():
        console.print(f"{name:<16} {path}")


@presets_app.command("show")
def presets_show(name: str):
    import yaml

    from rewind.config import presets as P

    try:
        console.print(yaml.safe_dump(P.resolve(name).model_dump(), sort_keys=False), highlight=False)
    except P.PresetError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e


@presets_app.command("validate")
def presets_validate():
    from rewind.config import presets as P

    bad = 0
    for name in P.find_files():
        try:
            p = P.resolve(name)
            console.print(f"[green]ok[/green] {name} ({len(p.slides)} slides{', extends ' + ' → '.join(p.chain[:-1]) if len(p.chain) > 1 else ''})")
        except P.PresetError as e:
            bad += 1
            console.print(f"[red]error[/red] {e}")
    raise typer.Exit(1 if bad else 0)


def _label(cfg: Config, year: int | None, label: str | None) -> tuple[str, Path]:
    from rewind.webdata import labels

    if label is None:
        label = str(year) if year else next(iter(labels(cfg.out_dir)), None)
    path = cfg.out_dir / str(label) / "stats.json"
    if not label or not path.is_file():
        console.print(f"[red]No stats for {label or 'any year'} in {cfg.out_dir}. Run `rewind stats` first.[/red]")
        raise typer.Exit(1)
    return label, path


@app.command()
def ai(
    only: Annotated[str | None, typer.Option(help="Comma list: analysis,captions,tts,images")] = None,
    year: Annotated[int | None, typer.Option()] = None,
    all_time: Annotated[bool, typer.Option("--all-time")] = False,
    preset: Annotated[str, typer.Option(help="Write captions/narration for this preset's slides")] = "all-out",
    worker: Annotated[bool, typer.Option("--worker", help="Serve analysis, TTS and images to other machines")] = False,
    host: Annotated[str, typer.Option(help="--worker: address to listen on (0.0.0.0 for the LAN)")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="--worker: port")] = 8766,
    config: ConfigOpt = Path("config.yaml"),
):
    """Local AI (optional): audio analysis, LLM captions, narration, card art. Then rewrites stats.json."""
    from rewind.ai.run import STAGES, run_ai

    cfg = _cfg(config)
    if worker:
        import os

        import uvicorn

        from rewind.ai.worker import TOKEN_ENV, create_app

        if host not in ("127.0.0.1", "localhost") and not os.environ.get(TOKEN_ENV):
            console.print(f"[yellow]warning:[/yellow] listening on {host} without {TOKEN_ENV}; anyone on the network can use this worker")
        console.print(f"AI worker on http://{host}:{port}  (set ai.remote on the other machine)")
        uvicorn.run(create_app(cfg, log=console.print), host=host, port=port, log_level="warning")
        return
    stages = set(only.split(",")) if only else None
    if stages and not stages <= set(STAGES):
        console.print(f"[red]unknown stage(s): {', '.join(stages - set(STAGES))}[/red]")
        raise typer.Exit(1)
    with _store(cfg) as store, console.status("ai") as status:
        def progress(stage, i, n):
            status.update(f"{stage} {i + 1}/{n}" if n else stage)

        try:
            rep = run_ai(store, cfg, year=year, all_time=all_time, only=stages, preset=preset,
                         log=lambda m: console.print(m, highlight=False, markup=False), progress=progress)
        except (ValueError, RuntimeError) as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1) from e
    console.print(f"[green]wrote[/green] {rep['stats']}")


@app.command()
def render(
    preset: Annotated[str, typer.Option()] = "minimal",
    year: Annotated[int | None, typer.Option()] = None,
    label: Annotated[str | None, typer.Option(help="e.g. all-time (default: latest year)")] = None,
    theme: Annotated[str | None, typer.Option(help="Override the preset's theme")] = None,
    share_safe: Annotated[bool, typer.Option("--share-safe", help="No copyrighted audio clips")] = False,
    stills: Annotated[bool, typer.Option("--stills/--no-stills", help="--no-stills: only the video, no PNGs")] = True,
    video: Annotated[bool, typer.Option("--video/--no-video", help="--no-video: only the PNGs, no video (much faster)")] = True,
    config: ConfigOpt = Path("config.yaml"),
):
    """Render the story to out/<label>/rewind-<preset>.mp4 and PNGs to stills-<preset>/ (needs Node.js).

    Both by default; --no-stills for only the video, --no-video for only the pictures.
    """
    from rewind.config import presets as P
    from rewind.render import RenderError
    from rewind.render import render as run

    cfg = _cfg(config)
    label, stats_path = _label(cfg, year, label)
    try:
        p = P.resolve(preset)
    except P.PresetError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e
    pj = P.web_json(p)
    try:
        pj["target_seconds"] = P.target_seconds(p)
    except P.PresetError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e
    if theme:
        pj["theme"] = theme
    safe = share_safe or p.video.share_safe
    out = stats_path.parent / (f"rewind-{p.name}-share-safe.mp4" if safe else f"rewind-{p.name}.mp4")
    bed = None
    if safe:
        from rewind.media.bed import BPM, write_bed

        src = f"media/bed/rewind-bed-{BPM}.wav"
        bed = {"src": src, **write_bed(stats_path.parent / src)}
    if not video and not stills:
        console.print("[red]Nothing to do: --no-video needs --stills.[/red]")
        raise typer.Exit(1)
    try:
        run(stats_path, pj, out, audio=not safe, bed=bed, video=video,
            stills=stats_path.parent / f"stills-{p.name}" if stills else None, log=lambda m: console.print(m, highlight=False))
    except RenderError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1) from e


@app.command()
def serve(
    port: Annotated[int, typer.Option()] = 8765,
    host: Annotated[str, typer.Option(help="0.0.0.0 to open it to your network")] = "127.0.0.1",
    preset: Annotated[str, typer.Option(help="Default preset in the player")] = "minimal",
    open_browser: Annotated[bool, typer.Option("--open/--no-open")] = True,
    config: ConfigOpt = Path("config.yaml"),
):
    """Web story player at http://127.0.0.1:8765."""
    import threading
    import webbrowser

    import uvicorn

    from rewind.server import create_app

    cfg = _cfg(config)
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}/"
    console.print(f"Rewind player on [bold]{url}[/bold]  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(cfg.out_dir, preset), host=host, port=port, log_level="warning")


@app.command("export-web")
def export_web(
    out: Annotated[Path, typer.Option(help="Folder to write")] = Path("out/site"),
    preset: Annotated[str, typer.Option(help="Default preset in the player")] = "minimal",
    config: ConfigOpt = Path("config.yaml"),
):
    """Write the player and your stats as static files you can host anywhere."""
    import json
    import shutil

    from rewind.config import presets as P
    from rewind.webdata import WEB_DIST, index, labels

    cfg = _cfg(config)
    if not (WEB_DIST / "index.html").is_file():
        console.print("[red]The web app isn't built (pnpm -C web build).[/red]")
        raise typer.Exit(1)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(WEB_DIST, out)
    data = out / "data"
    (data / "presets").mkdir(parents=True)
    (data / "index.json").write_text(json.dumps(index(cfg.out_dir, preset)))
    for name in P.find_files():
        (data / "presets" / f"{name}.json").write_text(json.dumps(P.web_json(P.resolve(name))))
    for l in labels(cfg.out_dir):
        src = cfg.out_dir / l
        (data / l).mkdir()
        shutil.copy2(src / "stats.json", data / l / "stats.json")
        if (src / "media").is_dir():
            shutil.copytree(src / "media", data / l / "media")
    console.print(f"[green]wrote[/green] {out}  (serve it with any static file server)")


@app.command()
def build(
    preset: Annotated[str, typer.Option()] = "minimal",
    year: Annotated[int | None, typer.Option()] = None,
    api: Annotated[bool, typer.Option("--api/--no-api", help="Sync ListenBrainz first")] = True,
    config: ConfigOpt = Path("config.yaml"),
):
    """Run everything: ingest (API) → enrich → stats (year + all-time) → render."""
    cfg = _cfg(config)
    if api:
        ingest(api=True, export=None, config=config)
    enrich(only=None, limit=None, config=config)
    stats(year=year, all_time=False, config=config)
    stats(year=None, all_time=True, config=config)
    y = year or datetime.now(cfg.tz).year
    render(preset=preset, year=y, label=None, theme=None, share_safe=False, stills=True, config=config)


if __name__ == "__main__":
    app()
