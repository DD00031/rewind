"""Presets: YAML files with single inheritance (`extends`). Built-ins ship with the package;
user presets live in ~/.config/rewind/presets and may extend or override them."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

PKG = Path(__file__).resolve().parent.parent


def builtin_dir() -> Path:
    packaged = PKG / "_presets"
    return packaged if packaged.is_dir() else PKG.parent.parent / "presets"


def user_dir() -> Path:
    return Path.home() / ".config" / "rewind" / "presets"


class SlidesSection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order: list[str] | None = None  # full list, replaces the inherited one
    enable: list[str] = []
    disable: list[str] = []
    params: dict[str, dict] = {}


class Narration(BaseModel):
    captions: Literal["none", "template", "llm"] = "template"
    voice: bool = False


class Video(BaseModel):
    target_length: str | None = None  # e.g. "90s"
    fps: int = 30
    beat_sync: bool = False  # slide changes land on the music's beats
    music_bed: bool = True  # slides without their own clip keep the music going with another top track
    share_safe: bool = False  # no copyrighted audio: a generated backing loop instead


class Web(BaseModel):
    autoplay: bool = False
    quizzes: bool = True


class PresetFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    extends: str | None = None
    theme: str | None = None
    slides: SlidesSection = SlidesSection()
    narration: dict = {}
    video: dict = {}
    web: dict = {}


class SlideSpec(BaseModel):
    id: str
    params: dict = {}


class Preset(BaseModel):
    name: str
    theme: str = "mono"
    slides: list[SlideSpec] = []
    narration: Narration = Narration()
    video: Video = Video()
    web: Web = Web()
    chain: list[str] = Field(default_factory=list)  # inheritance, base first


class PresetError(ValueError):
    pass


def find_files() -> dict[str, Path]:
    """name -> file; user presets shadow built-ins of the same name."""
    out: dict[str, Path] = {}
    for d in (builtin_dir(), user_dir()):
        if d.is_dir():
            for p in sorted(d.glob("*.y*ml")):
                out[p.stem] = p
    return out


def read_file(path: Path) -> PresetFile:
    try:
        return PresetFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
    except Exception as e:
        raise PresetError(f"{path}: {e}") from e


def resolve(name: str, files: dict[str, Path] | None = None, _seen: tuple = ()) -> Preset:
    files = files if files is not None else find_files()
    if name in _seen:
        raise PresetError(f"preset inheritance loop: {' -> '.join((*_seen, name))}")
    if name not in files:
        raise PresetError(f"unknown preset {name!r}; known: {', '.join(sorted(files))}")
    f = read_file(files[name])
    base = resolve(f.extends, files, (*_seen, name)) if f.extends else Preset(name="base")

    ids = list(f.slides.order) if f.slides.order is not None else [s.id for s in base.slides]
    ids = [i for i in ids if i not in set(f.slides.disable)]
    for i in f.slides.enable:
        if i not in ids:
            # New slides go before the closing summary card.
            ids.insert(ids.index("summary-card") if "summary-card" in ids else len(ids), i)
    inherited = {s.id: s.params for s in base.slides}
    slides = [SlideSpec(id=i, params={**inherited.get(i, {}), **f.slides.params.get(i, {})}) for i in ids]
    return Preset(
        name=f.name,
        theme=f.theme or base.theme,
        slides=slides,
        narration=Narration.model_validate({**base.narration.model_dump(), **f.narration}),
        video=Video.model_validate({**base.video.model_dump(), **f.video}),
        web=Web.model_validate({**base.web.model_dump(), **f.web}),
        chain=[*base.chain, name] if f.extends else [name],
    )


def web_json(p: Preset) -> dict:
    """What the web player and the video renderer receive."""
    return {"name": p.name, "theme": p.theme, "slides": [s.model_dump() for s in p.slides],
            "web": p.web.model_dump(), "video": p.video.model_dump(), "narration": p.narration.model_dump()}


def target_seconds(p: Preset) -> float | None:
    """'90s', '2m', '1m30s' or '90' -> seconds."""
    import re

    v = (p.video.target_length or "").strip().lower()
    if not v:
        return None
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)m)?\s*(?:(\d+(?:\.\d+)?)s?)?", v)
    if not m or not any(m.groups()):
        raise PresetError(f"video.target_length {p.video.target_length!r}: use e.g. 90s, 2m or 1m30s")
    return float(m.group(1) or 0) * 60 + float(m.group(2) or 0)
