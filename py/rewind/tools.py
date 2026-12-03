"""External programs: ffmpeg (clips, beats, audio analysis) and Node.js (video rendering).

A system install wins. Otherwise the `video` extra provides both as Python wheels
(imageio-ffmpeg, nodejs-wheel-binaries), so the installer needs no package manager or sudo.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

MIN_NODE = 18


@lru_cache
def ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return None


def _node_version(exe: str) -> int:
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout
        return int(out.strip().lstrip("v").split(".")[0] or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def _bundled_node_dir() -> Path | None:
    try:
        import nodejs_wheel
    except ImportError:
        return None
    root = Path(nodejs_wheel.__file__).parent
    return root if os.name == "nt" else root / "bin"


@lru_cache
def node() -> tuple[str, str] | None:
    """(path to node, where it came from: "system" or "bundled"), or None."""
    found = shutil.which("node")
    if found and _node_version(found) >= MIN_NODE:
        return found, "system"
    d = _bundled_node_dir()
    if d:
        exe = d / ("node.exe" if os.name == "nt" else "node")
        if exe.is_file():
            return str(exe), "bundled"
    return None


def node_env() -> dict[str, str]:
    """Environment for Node subprocesses: the chosen node first on PATH, so npm scripts find it too."""
    env = dict(os.environ)
    n = node()
    if n and n[1] == "bundled":
        env["PATH"] = str(Path(n[0]).parent) + os.pathsep + env.get("PATH", "")
    return env


def package_manager() -> list[str] | None:
    """pnpm if installed, else npm (system or the bundled one, run through node)."""
    pnpm = shutil.which("pnpm")
    if pnpm:
        return [pnpm]
    n = node()
    if n and n[1] == "system" and shutil.which("npm"):
        return [shutil.which("npm")]  # type: ignore[list-item]
    d = _bundled_node_dir()
    if n and d:
        for cli in (d.parent / "lib" / "node_modules" / "npm" / "bin" / "npm-cli.js",
                    d / "node_modules" / "npm" / "bin" / "npm-cli.js"):
            if cli.is_file():
                return [n[0], str(cli)]
    return None
