"""Dominant colours of an image (album art palettes for themes and cards)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def extract_palette(path: Path | str, n: int = 5) -> list[str]:
    with Image.open(path) as im:
        im = im.convert("RGB").resize((64, 64))
        q = im.quantize(colors=12, method=Image.Quantize.MEDIANCUT)
        pal = q.getpalette()[: 12 * 3]
        counts = sorted(q.getcolors() or [], reverse=True)
    picked: list[tuple[int, int, int]] = []
    for _count, idx in counts:
        rgb = tuple(pal[idx * 3: idx * 3 + 3])
        if all(sum((a - b) ** 2 for a, b in zip(rgb, p)) > 40 ** 2 for p in picked):
            picked.append(rgb)
        if len(picked) == n:
            break
    return ["#%02x%02x%02x" % c for c in picked]
