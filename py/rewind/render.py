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


def _env() -> dict[str, str]:
    from rewind.tools import node_env

    return node_env()


def node_bin() -> str:
    from rewind.tools import MIN_NODE, node

    n = node()
    if not n:
        raise RenderError(f"Rendering video needs Node.js {MIN_NODE}+. Install it from https://nodejs.org, or reinstall "
                          "Rewind with the `video` extra (the installer asks), which bundles it. The web player doesn't need it.")
    return n[0]


def install_deps(proj: Path, log: Callable[[str], None]) -> None:
    from rewind.tools import node_env, package_manager

    node_bin()
    pm = package_manager()
    if not pm:
        raise RenderError("found Node.js but neither pnpm nor npm")
    if Path(pm[-1]).stem.startswith("pnpm"):
        attempts = [[*pm, "install", "--frozen-lockfile"], [*pm, "install"]]
    else:
        attempts = [[*pm, "install", "--no-audit", "--no-fund", "--progress=false", "--loglevel=error"]]
    log(f"installing video renderer dependencies in {proj} (first run only)…")
    for cmd in attempts:
        if subprocess.run(cmd, cwd=proj, env=node_env()).returncode == 0:
            return
    raise RenderError(f"`{' '.join(attempts[-1])}` failed in {proj}")


def ensure_browser(log: Callable[[str], None]) -> None:
    """Fetch Remotion's headless Chrome ahead of the first render."""
    proj = web_project(log)
    r = subprocess.run([node_bin(), str(proj / "scripts" / "ensure-browser.mjs")], cwd=proj, env=_env(),
                       capture_output=True, text=True, encoding="utf-8")
    fallback = None
    for line in r.stdout.splitlines():
        if line.startswith("REWIND_BROWSER_FALLBACK "):
            fallback = json.loads(line.split(" ", 1)[1])
        elif not line.startswith("browser "):
            log(line)
    if r.returncode == 0:
        return
    if not fallback:
        raise RenderError("couldn't download the headless browser for rendering:\n" + r.stderr[-1500:])
    log(f"the renderer's download failed ({fallback['error'][:80]}…); retrying with resume")
    _fetch_browser(proj, fallback, log)


def _fetch_browser(proj: Path, info: dict, log: Callable[[str], None], attempts: int = 8) -> None:
    """Download and unpack the browser where Remotion looks for it:
    node_modules/.remotion/chrome-headless-shell/<version>/<platform>/chrome-headless-shell-<platform>/ + VERSION."""
    import time
    import zipfile

    import httpx

    folder = proj / "node_modules" / ".remotion" / "chrome-headless-shell" / info["version"]
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "download.zip.part"
    for attempt in range(1, attempts + 1):
        have = archive.stat().st_size if archive.exists() else 0
        try:
            headers = {"Range": f"bytes={have}-"} if have else {}
            with httpx.stream("GET", info["url"], headers=headers, follow_redirects=True, timeout=60) as resp:
                if resp.status_code == 416:  # already complete
                    break
                resp.raise_for_status()
                mode = "ab" if have and resp.status_code == 206 else "wb"
                with archive.open(mode) as fh:
                    for chunk in resp.iter_bytes(1 << 20):
                        fh.write(chunk)
            break
        except httpx.HTTPError as e:
            if attempt == attempts:
                raise RenderError(f"couldn't download the headless browser from {info['url']}: {e}") from e
            log(f"browser download interrupted ({e.__class__.__name__}); resuming…")
            time.sleep(min(2 * attempt, 10))
    platform = info["platform"]
    out = folder / platform
    shutil.rmtree(out, ignore_errors=True)
    try:
        with zipfile.ZipFile(archive) as z:
            z.extractall(out)
    except zipfile.BadZipFile as e:
        archive.unlink(missing_ok=True)
        raise RenderError("the downloaded browser archive is damaged; run `rewind setup` again") from e
    archive.unlink(missing_ok=True)
    for stale in folder.glob("*.zip"):  # Remotion's own half-finished download
        stale.unlink(missing_ok=True)
    (folder / "download.lock").unlink(missing_ok=True)
    target = out / f"chrome-headless-shell-{platform}"
    if not target.is_dir():  # Linux archives use other folder names (see Remotion's BrowserFetcher)
        for sub in out.iterdir():
            if sub.is_dir():
                if (sub / "chrome").is_file() and not (sub / "chrome-headless-shell").exists():
                    (sub / "chrome").rename(sub / "chrome-headless-shell")
                sub.rename(target)
                break
    if os.name != "nt":  # zipfile drops the executable bits
        for f in target.rglob("*"):
            if f.is_file():
                f.chmod(f.stat().st_mode | 0o755)
    (folder / "VERSION").write_text(info["version"], encoding="utf-8")
    log("headless browser ready")


def template_captions(stats: dict, slides: list[dict], log: Callable[[str], None]) -> dict[str, str]:
    """slide id -> template caption, straight from the TypeScript slides (web/scripts/captions.mjs)."""
    import tempfile

    proj = web_project(log)
    with tempfile.TemporaryDirectory() as tmp:
        props = Path(tmp) / "props.json"
        props.write_text(json.dumps({"stats": stats, "slides": slides}), encoding="utf-8")
        r = subprocess.run([node_bin(), str(proj / "scripts" / "captions.mjs"), "--props", str(props)],
                           cwd=proj, env=_env(), capture_output=True, text=True, encoding="utf-8")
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
    # Fetch the browser through our resumable path first; Remotion's own download (inside
    # selectComposition) has no fallback when the connection is reset partway.
    ensure_browser(lambda line: None if line == "headless browser ready" else log(line))
    cmd = [node_bin(), str(proj / "scripts" / "render.mjs"), "--props", str(props_path),
           "--public-dir", str(label_dir), "--out", str(out)]
    if stills:
        cmd += ["--stills", str(stills)]
    if not video:
        cmd += ["--no-video", "1"]
    proc = subprocess.Popen(cmd, cwd=proj, env=_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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
