"""User configuration (config.yaml + .env)."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Origin = Literal["spotify", "navidrome", "other"]


class OriginRule(BaseModel):
    """First matching rule wins. Every field in `match` must regex-search (case-insensitive)
    the listen's `additional_info` value of that name."""

    origin: Origin
    match: dict[str, str]


DEFAULT_ORIGIN_RULES: list[OriginRule] = [
    OriginRule(origin="navidrome", match={"submission_client": "navidrome"}),
    OriginRule(origin="navidrome", match={"media_player": "navidrome"}),
    OriginRule(origin="spotify", match={"music_service": "spotify"}),
    OriginRule(origin="spotify", match={"music_service_name": "spotify"}),
    OriginRule(origin="spotify", match={"submission_client": "spotify"}),
    OriginRule(origin="spotify", match={"media_player": "spotify"}),
    OriginRule(origin="spotify", match={"origin_url": r"open\.spotify\.com"}),
    OriginRule(origin="spotify", match={"spotify_id": "."}),
]


class ListenBrainzConfig(BaseModel):
    user: str | None = None
    base_url: str = "https://api.listenbrainz.org"
    page_size: int = Field(100, ge=1, le=100)


class NavidromeConfig(BaseModel):
    url: str | None = None
    user: str | None = None
    music_root: Path | None = None  # password comes from NAVIDROME_PASSWORD in .env
    clips: bool = True
    # Length of the audio clips. The web story waits on each slide while the music plays, so longer clips
    # mean fewer changes of song; changing this re-cuts the clips on the next `rewind enrich`.
    clip_seconds: int = Field(60, ge=10, le=180)
    match_min_confidence: float = 0.8


class MusicBrainzConfig(BaseModel):
    enabled: bool = True
    contact: str | None = None  # e.g. an email or URL; MusicBrainz asks clients to identify themselves


class CoverArtConfig(BaseModel):
    enabled: bool = True
    limit: int = 300  # most played releases
    artists: bool = True  # artist photos (Navidrome, then Wikidata/Wikimedia Commons)
    artist_limit: int = 100  # most played artists


class DedupConfig(BaseModel):
    window_seconds: int = Field(30, ge=0)


class StatsConfig(BaseModel):
    top_n: int = Field(50, ge=5)
    session_gap_minutes: int = 30
    average_track_ms: int = 210_000
    discovery_baseline_days: int = 180
    lost_and_found_min_plays: int = 10


class LLMConfig(BaseModel):
    provider: Literal["openai-compatible", "none"] = "openai-compatible"
    base_url: str = "http://localhost:11434/v1"  # Ollama; LM Studio is http://localhost:1234/v1
    model: str = "qwen3:8b"  # any local model; qwen3:30b writes better with 32 GB+ of memory
    timeout_seconds: float = 300
    temperature: float = 0.7
    # "none" turns off "thinking" on reasoning models (much faster, fine for short copy); dropped
    # automatically if the server doesn't know the parameter.
    reasoning_effort: str | None = "none"


class TTSConfig(BaseModel):
    engine: Literal["kokoro", "none"] = "kokoro"
    voice: str = "default"  # kokoro voice id, e.g. af_heart, bf_emma; "default" = af_heart
    speed: float = 1.0


class AudioAnalysisConfig(BaseModel):
    engine: Literal["librosa+clap", "numpy", "none"] = "librosa+clap"  # falls back to numpy when not installed
    limit: int = Field(1500, ge=1)  # most played matched tracks


class ImageConfig(BaseModel):
    engine: Literal["diffusers", "comfyui", "mflux", "none"] = "diffusers"
    model: str = "auto"  # auto = chosen by available memory
    comfyui_url: str = "http://localhost:8188"
    comfyui_checkpoint: str | None = None
    limit: int = 6  # trading-card art for the top N artists, plus one background


class AIConfig(BaseModel):
    device: Literal["auto", "cuda", "mps", "cpu"] = "auto"
    llm: LLMConfig = LLMConfig()
    tts: TTSConfig = TTSConfig()
    audio_analysis: AudioAnalysisConfig = AudioAnalysisConfig()
    image: ImageConfig = ImageConfig()
    remote: str | None = None  # http://other-machine:8766 to send analysis/images/TTS to `rewind ai --worker`


class DateRange(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    from_: date = Field(alias="from")
    to: date  # inclusive

    @model_validator(mode="after")
    def _order(self) -> "DateRange":
        if self.to < self.from_:
            raise ValueError("range.to must be on or after range.from")
        return self


class Config(BaseModel):
    timezone: str = "Europe/Amsterdam"
    data_dir: Path = Path("data")
    out_dir: Path = Path("out")
    range: DateRange | None = None
    listenbrainz: ListenBrainzConfig = ListenBrainzConfig()
    navidrome: NavidromeConfig = NavidromeConfig()
    musicbrainz: MusicBrainzConfig = MusicBrainzConfig()
    coverart: CoverArtConfig = CoverArtConfig()
    dedup: DedupConfig = DedupConfig()
    stats: StatsConfig = StatsConfig()
    origin_rules: list[OriginRule] = Field(default_factory=lambda: list(DEFAULT_ORIGIN_RULES))
    ai: AIConfig = AIConfig()

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"unknown timezone {v!r}") from e
        return v

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "rewind.duckdb"

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"


def load_config(path: Path | None = None) -> Config:
    """Load config.yaml (optional) and .env next to it. Relative paths resolve against the config's folder."""
    path = path or Path("config.yaml")
    base = path.parent.resolve()
    load_dotenv(base / ".env")
    data = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cfg = Config.model_validate(data)
    cfg.data_dir = (base / cfg.data_dir).resolve()
    cfg.out_dir = (base / cfg.out_dir).resolve()
    return cfg


def secret(name: str) -> str | None:
    """Read a secret from the environment (.env). Never log the value."""
    v = os.environ.get(name)
    return v.strip() if v else None


CONFIG_TEMPLATE = """\
# Rewind configuration. Secrets go in .env, not here.
timezone: Europe/Amsterdam       # all ListenBrainz timestamps are UTC; stats use this zone
data_dir: data
out_dir: out
# range: {from: 2026-01-01, to: 2026-12-31}   # default: calendar year passed to `rewind stats`

listenbrainz:
  user: your-listenbrainz-username

navidrome:
  url: http://localhost:4533
  user: your-navidrome-user
  # music_root: /srv/music        # read files directly when readable (fastest);
  #                               # needs "Report Real Path" enabled for the player in Navidrome
  clips: true                    # cut clips of your top tracks with ffmpeg
  clip_seconds: 60               # clip length (10-180); changing it re-cuts them on the next enrich

musicbrainz:
  enabled: true
  # contact: you@example.com     # optional; MusicBrainz asks API clients to identify themselves

coverart:
  enabled: true
  limit: 300                     # covers for the N most played releases
  artists: true                  # artist photos from Navidrome, else Wikidata (album art when none)
  artist_limit: 100              # photos for the N most played artists

dedup:
  window_seconds: 30             # same track+artist within ±N s counts once

stats:
  top_n: 50
  session_gap_minutes: 30
  average_track_ms: 210000       # used when no duration is known

# Local AI, all optional (`rewind ai`). Nothing leaves your machine.
ai:
  device: auto                   # auto | cuda | mps | cpu
  llm:
    base_url: http://localhost:11434/v1   # any OpenAI-compatible server: Ollama, LM Studio, llama.cpp
    model: qwen3:8b              # with 32 GB+ of memory, qwen3:30b writes better
  tts:
    engine: kokoro               # kokoro | none   (narration; the installer can add it)
    voice: default
  audio_analysis:
    engine: librosa+clap         # librosa+clap | numpy | none   (CLAP comes with the local AI part)
  image:
    engine: diffusers            # diffusers | comfyui | mflux | none
  # remote: http://my-laptop:8766  # send analysis, TTS and images to `rewind ai --worker` there

# origin_rules: first match wins; fields come from the listen's additional_info.
# Run `rewind doctor` to check the split, then `rewind reclassify` after editing.
# origin_rules:
#   - {origin: navidrome, match: {submission_client: navidrome}}
#   - {origin: spotify, match: {music_service: spotify}}
"""

ENV_TEMPLATE = """\
LISTENBRAINZ_TOKEN=
NAVIDROME_PASSWORD=
"""
