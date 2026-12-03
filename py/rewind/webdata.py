"""The data tree the web player reads. `rewind serve` serves it; `rewind export-web` writes it as files.

  data/index.json               labels, presets, defaults
  data/presets/<name>.json      resolved presets
  data/<label>/stats.json       from out/<label>/
  data/<label>/media/...        covers and clips copied by `rewind stats`
"""

from __future__ import annotations

from pathlib import Path

from rewind.config import presets as P

WEB_DIST = Path(__file__).resolve().parent / "web_dist"


def labels(out_dir: Path) -> list[str]:
    if not out_dir.is_dir():
        return []
    found = [d.name for d in out_dir.iterdir() if (d / "stats.json").is_file()]
    years = sorted((l for l in found if l.isdigit()), reverse=True)
    return years + sorted(l for l in found if not l.isdigit())


def index(out_dir: Path, default_preset: str = "minimal", editable: bool = False) -> dict:
    """`editable`: the player may save presets (only `rewind serve`, only from this machine)."""
    ls = labels(out_dir)
    names = sorted(P.find_files())
    return {"labels": ls, "presets": names, "default_label": ls[0] if ls else None,
            "default_preset": default_preset if default_preset in names else (names[0] if names else "minimal"),
            "editable": editable, "user_presets": [n for n in names if P.user_file(n)] if editable else []}


def safe_join(root: Path, rel: str) -> Path | None:
    p = (root / rel).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return None
    return p
