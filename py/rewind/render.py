"""`rewind render`: hand stats + preset to the Remotion project (Node) and write an MP4."""

from __future__ import annotations

import filecmp
import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from rewind import __version__

PKG = Path(__file__).resolve().parent


class RenderError(RuntimeError):
    pass


def cache_root() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "rewind"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "rewind"


def web_project(log: Callable[[str], None]) -> Path:
    """The Remotion project: the checkout's web/ when running from source, else a cached copy of the
    sources that ship inside the package (installed once with pnpm or npm)."""
    checkout = PKG.parent.parent / "web"
    if (checkout / "package.json").is_file():
        proj = checkout
    else:
        src = PKG / "_web"
        if not (src / "package.json").is_file():
            raise RenderError("this installation has no web sources; reinstall rewind")
        proj = cache_root() / f"web-{__version__}"
        if not (proj / "package.json").is_file() or not filecmp.cmp(src / "package.json", proj / "package.json", shallow=False):
            shutil.rmtree(proj, ignore_errors=True)
        shutil.copytree(src, proj, dirs_exist_ok=True)
    if not (proj / "node_modules" / "remotion").is_dir():
        install_deps(proj, log)
    return proj


def node_bin() -> str:
    node = shutil.which("node")
    if not node:
        raise RenderError("Rendering video needs Node.js 18 or newer (https://nodejs.org). The web player doesn't.")
    out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    if int(out.split(".")[0] or 0) < 18:
        raise RenderError(f"Node.js {out} is too old; rendering needs 18 or newer.")
    return node


def install_deps(proj: Path, log: Callable[[str], None]) -> None:
    node_bin()
    pnpm, npm = shutil.which("pnpm"), shutil.which("npm")
    if pnpm:
        attempts = [[pnpm, "install", "--frozen-lockfile"], [pnpm, "install"]]
    elif npm:
        attempts = [[npm, "install", "--no-audit", "--no-fund"]]
    else:
        raise RenderError("found node but neither pnpm nor npm")
    log(f"installing video renderer dependencies in {proj} (first run only)…")
    for cmd in attempts:
        if subprocess.run(cmd, cwd=proj).returncode == 0:
            return
    raise RenderError(f"`{' '.join(attempts[-1])}` failed in {proj}")


def template_captions(stats: dict, slides: list[dict], log: Callable[[str], None]) -> dict[str, str]:
    """slide id -> template caption, straight from the TypeScript slides (web/scripts/captions.mjs)."""
    import tempfile

    proj = web_project(log)
    with tempfile.TemporaryDirectory() as tmp:
        props = Path(tmp) / "props.json"
        props.write_text(json.dumps({"stats": stats, "slides": slides}), encoding="utf-8")
        r = subprocess.run([node_bin(), str(proj / "scripts" / "captions.mjs"), "--props", str(props)],
                           cwd=proj, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RenderError("couldn't read the slide captions:\n" + r.stderr[-2000:])
    return json.loads(r.stdout)


def render(stats_path: Path, preset: dict, out: Path, *, audio: bool, stills: Path | None,
           log: Callable[[str], None], bed: dict | None = None, video: bool = True) -> Path:
    label_dir = stats_path.parent
    props = {"stats": json.loads(stats_path.read_text(encoding="utf-8")), "slides": preset["slides"],
             "theme": preset["theme"], "mode": "video", "audio": audio, "mediaBase": None,
             "captions": preset.get("narration", {}).get("captions", "template"),
             "targetSeconds": preset.get("target_seconds"),
             "beatSync": bool(preset.get("video", {}).get("beat_sync")),
             "musicBed": bool(preset.get("video", {}).get("music_bed", True)),
             "bed": bed,
             "voice": bool(preset.get("narration", {}).get("voice"))}
    props_path = label_dir / ".render-props.json"
    props_path.write_text(json.dumps(props), encoding="utf-8")
    proj = web_project(log)
    cmd = [node_bin(), str(proj / "scripts" / "render.mjs"), "--props", str(props_path),
           "--public-dir", str(label_dir), "--out", str(out)]
    if stills:
        cmd += ["--stills", str(stills)]
    if not video:
        cmd += ["--no-video", "1"]
    proc = subprocess.Popen(cmd, cwd=proj, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail: list[str] = []
    for line in proc.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-30:]
        if os.environ.get("REWIND_RENDER_LOG") or line.startswith(("progress", "skipped", "wrote", "rendering", "bundling")):
            log(line)
    if proc.wait() != 0:
        raise RenderError("render failed:\n" + "\n".join(tail))
    props_path.unlink(missing_ok=True)
    return out
