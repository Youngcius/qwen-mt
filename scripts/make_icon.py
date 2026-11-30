#!/usr/bin/env python
"""Build build_assets/QwenTrans.icns from the favicon.

macOS app icons are not full-bleed: the artwork sits in an 824 px rounded
tile, centred on a 1024 px transparent canvas, with a soft shadow. An icon
that fills the whole canvas looks oversized next to every other app in the
Dock.

Needs Pillow (see requirements-build.txt):

    python scripts/make_icon.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "build_assets" / "QwenTrans.icns"

CANVAS = 1024
TILE = 824
RADIUS = 185


def load_artwork() -> Image.Image:
    for name in ("favicon.png", "favicon.ico"):
        path = ROOT / name
        if path.exists():
            return Image.open(path).convert("RGB")
    raise SystemExit("No favicon.png or favicon.ico next to the project root.")


def fit_artwork(art: Image.Image) -> Image.Image:
    if min(art.size) >= 256:
        return art.resize((TILE, TILE), Image.LANCZOS)
    # A tiny source turns to mush when enlarged this far. Blurring it and then
    # pushing every tone toward black or white redraws the shapes with clean
    # edges, which suits flat, high-contrast artwork.
    soft = art.resize((TILE, TILE), Image.BICUBIC).filter(ImageFilter.GaussianBlur(3))
    curve = [round(255 / (1 + math.exp(-(value - 128) / 14))) for value in range(256)]
    return soft.point(curve * 3)


def compose(art: Image.Image) -> Image.Image:
    mask = Image.new("L", (TILE, TILE), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, TILE - 1, TILE - 1), RADIUS, fill=255)
    offset = (CANVAS - TILE) // 2

    shadow = Image.new("L", (CANVAS, CANVAS), 0)
    shadow.paste(mask.point(lambda value: value * 0.35), (offset, offset + 12))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))

    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    canvas.paste((0, 0, 0, 255), (0, 0), shadow)
    canvas.paste(art, (offset, offset), mask)
    return canvas


def main() -> None:
    icon = compose(fit_artwork(load_artwork()))
    OUTPUT.parent.mkdir(exist_ok=True)
    icon.save(OUTPUT, format="ICNS")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
