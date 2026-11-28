#!/usr/bin/env python3
"""Render NOVA's monochrome launcher artwork, matching its welcome logo.

No external images or networks are needed. The icon is a light rounded
square with a single bold dark N. Nothing orbital, colored, or decorative.
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "android-prototype" / "app" / "src" / "main" / "res"
BASE = 768
INK = (22, 22, 24, 255)
PAPER = (241, 241, 243, 255)


def choose_font(size: int) -> ImageFont.FreeTypeFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise RuntimeError("Missing DejaVu/Liberation bold font for NOVA icon")


def render() -> Image.Image:
    canvas = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    margin = round(BASE * 0.055)
    draw.rounded_rectangle(
        (margin, margin, BASE - margin - 1, BASE - margin - 1),
        radius=round(BASE * 0.225),
        fill=PAPER,
    )
    font = choose_font(440)
    bbox = draw.textbbox((0, 0), "N", font=font)
    x = round((BASE - (bbox[2] - bbox[0])) / 2 - bbox[0])
    y = round((BASE - (bbox[3] - bbox[1])) / 2 - bbox[1])
    draw.text((x, y), "N", font=font, fill=INK)
    return canvas


def main() -> None:
    original = render()
    densities = {
        "mdpi": 48,
        "hdpi": 72,
        "xhdpi": 96,
        "xxhdpi": 144,
        "xxxhdpi": 192,
    }
    for density, size in densities.items():
        file = RES / f"mipmap-{density}" / "ic_launcher.png"
        file.parent.mkdir(parents=True, exist_ok=True)
        original.resize((size, size), Image.Resampling.LANCZOS).save(file, "PNG")
        print(file.relative_to(ROOT), size)
    preview = RES / "mipmap-nodpi" / "nova_launcher_preview.png"
    preview.parent.mkdir(parents=True, exist_ok=True)
    original.resize((512, 512), Image.Resampling.LANCZOS).save(preview, "PNG")
    print(preview.relative_to(ROOT), 512)


if __name__ == "__main__":
    main()
