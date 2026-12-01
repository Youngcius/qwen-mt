#!/usr/bin/env python
"""Build the app icons from the favicon.

Writes build_assets/QwenTrans.icns for the desktop app and the PNG icons the
web app needs for the iPhone home screen and other browsers.

macOS app icons are not full-bleed: the artwork sits in an 824 px rounded
tile, centred on a 1024 px transparent canvas, with a soft shadow. An icon
that fills the whole canvas looks oversized next to every other app in the
Dock.

Home-screen icons are the opposite: full-bleed and opaque, because iOS and
Android cut their own rounded shape from the square.

Needs Pillow (see requirements-build.txt):

    python scripts/make_icon.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "build_assets" / "QwenTrans.icns"
WEB_ICONS = {
    ROOT / "web" / "apple-touch-icon.png": 180,
    ROOT / "web" / "icon-192.png": 192,
    ROOT / "web" / "icon-512.png": 512,
}

CANVAS = 1024
TILE = 824
RADIUS = 185


def load_artwork() -> Image.Image:
    for name in ("favicon.png", "favicon.ico"):
        path = ROOT / name
        if path.exists():
            return Image.open(path).convert("RGB")
    raise SystemExit("No favicon.png or favicon.ico next to the project root.")


def fit_artwork(art: Image.Image, size: int = TILE) -> Image.Image:
    if min(art.size) >= 256:
        return art.resize((size, size), Image.LANCZOS)
    # A tiny source turns to mush when enlarged this far. Blurring it and then
    # pushing every tone toward black or white redraws the shapes with clean
    # edges, which suits flat, high-contrast artwork.
    blur = ImageFilter.GaussianBlur(3 * size / TILE)
    soft = art.resize((size, size), Image.BICUBIC).filter(blur)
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
    art = load_artwork()
    icon = compose(fit_artwork(art))
    OUTPUT.parent.mkdir(exist_ok=True)
    icon.save(OUTPUT, format="ICNS")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")

    full_bleed = fit_artwork(art, CANVAS)
    for path, size in WEB_ICONS.items():
        full_bleed.resize((size, size), Image.LANCZOS).save(path, optimize=True)
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
