"""`rewind ai`: audio analysis -> stats -> LLM text -> narration -> images, then stats.json again.

Every stage is optional and skips with a reason when its engine isn't available. Results are stored
in DuckDB with a fingerprint of the stats, so `rewind stats` keeps them until the numbers change.
"""

from __future__ import annotations

from collections.abc import Callable

from rewind.ai import results
from rewind.config.settings import Config
from rewind.store.db import Store

STAGES = ("analysis", "captions", "tts", "images")


def caption_slides(preset: str) -> list[dict]:
    from rewind.config import presets as P

    return P.web_json(P.resolve(preset))["slides"]


def run_ai(store: Store, cfg: Config, *, year: int | None, all_time: bool, only: set[str] | None, preset: str,
           log: Callable[[str], None], progress: Callable[[str, int, int], None] | None = None) -> dict:
    from rewind.stats.engine import compute_stats, write_stats

    stages = only or set(STAGES)
    report: dict = {}
    remote = None
    if cfg.ai.remote:
        from rewind.ai.worker import RemoteWorker

        remote = RemoteWorker(cfg.ai.remote)
        info = remote.info()
        log(f"ai worker: {cfg.ai.remote} ({info.get('name')}, {info.get('device')})")

    if "analysis" in stages:
        from rewind.ai.audio_analysis import analyze_library

        report["analysis"] = analyze_library(store, cfg, log=log, progress=progress)
        log(f"analysis: {report['analysis']}")

    stats = compute_stats(store, cfg, year=year, all_time=all_time)
    label_media = cfg.media_dir

    if "captions" in stages:
        report["captions"] = _captions(store, cfg, stats, preset, log, progress)
        stats = compute_stats(store, cfg, year=year, all_time=all_time)

    if "tts" in stages:
        report["tts"] = _tts(store, cfg, stats, preset, remote, log, progress)
        stats = compute_stats(store, cfg, year=year, all_time=all_time)

    if "images" in stages:
        report["images"] = _images(store, cfg, stats, remote, log, progress)
        stats = compute_stats(store, cfg, year=year, all_time=all_time)

    path = write_stats(stats, cfg.out_dir, label_media)
    report["stats"] = str(path)
    return report


def _captions(store, cfg, stats, preset, log, progress=None) -> str:
    from rewind.ai.llm import LLM, LLMError
    from rewind.ai.narrative import write_captions, write_story
    from rewind.config.settings import secret
    from rewind.render import RenderError, template_captions

    if cfg.ai.llm.provider == "none":
        log("captions: LLM disabled in config (template captions stay)")
        return "disabled"
    llm = LLM(cfg.ai.llm, api_key=secret("REWIND_LLM_API_KEY"))
    ok, msg = llm.available()
    if not ok:
        log(f"captions: skipped, {msg}")
        return "skipped"
    log(f"captions: writing with {msg}")
    try:
        story = write_story(llm, stats)
        results.save(store, stats, "story", story, llm.model)
        results.attach(store, stats)  # era names and the book title feed the captions
        templates = template_captions(stats.model_dump(mode="json"), caption_slides(preset), log)
        caps = write_captions(llm, stats, templates, story, progress)
    except (LLMError, RenderError) as e:
        log(f"captions: {e}")
        return "failed"
    results.save(store, stats, "captions", caps, llm.model)
    log(f"captions: {len(caps)} of {len(templates)} slides rewritten (the rest keep their template)")
    return f"{len(caps)}/{len(templates)}"


def _tts(store, cfg, stats, preset, remote, log, progress) -> str:
    from rewind.ai.tts import DEFAULT_VOICE, Kokoro, TTSUnavailable, narrate
    from rewind.render import RenderError, template_captions

    if cfg.ai.tts.engine == "none":
        log("tts: disabled in config")
        return "disabled"
    voice = DEFAULT_VOICE if cfg.ai.tts.voice == "default" else cfg.ai.tts.voice
    try:
        lines = template_captions(stats.model_dump(mode="json"), caption_slides(preset), log)
    except RenderError as e:
        log(f"tts: {e}")
        return "failed"
    if stats.ai:
        lines.update({k: v for k, v in stats.ai.captions.items() if k in lines})
    try:
        if remote:
            synth = lambda text: remote.tts(text, voice, cfg.ai.tts.speed)  # noqa: E731
        else:
            k = Kokoro(cfg.data_dir / "cache" / "models" / "kokoro", cfg.ai.device, log)
            synth = lambda text: k(text, voice, cfg.ai.tts.speed)  # noqa: E731
        label = stats.meta.label
        voice_files = narrate(lines, cfg.media_dir / "voice" / label, f"media/voice/{label}", synth, progress)
    except TTSUnavailable as e:
        log(f"tts: skipped, {e}")
        return "skipped"
    results.save(store, stats, "voice", voice_files, f"kokoro:{voice}")
    log(f"tts: {len(voice_files)} lines narrated ({sum(v['duration'] for v in voice_files.values()):.0f} s)")
    return str(len(voice_files))


def _images(store, cfg, stats, remote, log, progress) -> str:
    from rewind.ai.image import ImageUnavailable, engine, generate, jobs_for

    if cfg.ai.image.engine == "none":
        log("images: disabled in config")
        return "disabled"
    try:
        make = remote.image if remote else engine(cfg, log)
        label = stats.meta.label
        art = generate(jobs_for(stats, cfg.ai.image.limit), make, cfg.media_dir / "art" / label, f"media/art/{label}", progress)
    except ImageUnavailable as e:
        log(f"images: skipped, {e}")
        return "skipped"
    results.save(store, stats, "art", art, cfg.ai.image.engine)
    log(f"images: {len(art)} made")
    return str(len(art))
