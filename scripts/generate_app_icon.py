"""Generate Pale's multi-resolution Windows application icon from pale/assets/pale_logo.svg."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pale.icons.ico_writer import save_multi_size_ico
from pale.icons.svg_loader import render_svg_to_rgba


def render_app_logo_badge(logo_svg: Path, size: int = 512) -> Image.Image:
    """Render ``pale_logo.svg`` centered inside a rounded ``#800000`` square tile."""
    bg_color = (0x80, 0x00, 0x00, 255)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Draw rounded square mask and fill with logo's maroon background
    mask = Image.new("L", (size, size), 0)
    radius = max(4, int(round(size * 0.1875)))
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)

    tile = Image.new("RGBA", (size, size), bg_color)
    canvas.paste(tile, (0, 0), mask)

    # Render SVG preserving aspect ratio and composite cleanly onto the rounded tile
    svg_size = int(round(size * 0.92))
    logo_img = render_svg_to_rgba(logo_svg, size=svg_size)

    # Clip logo to the rounded mask as well so its internal rect respects rounded corners
    centered_logo = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset = (size - svg_size) // 2
    centered_logo.paste(logo_img, (offset, offset), logo_img)
    canvas.paste(centered_logo, (0, 0), mask)
    return canvas


def main() -> Path:
    logo_svg = ROOT_DIR / "pale" / "assets" / "pale_logo.svg"
    output = ROOT_DIR / "pale" / "assets" / "app_icon.ico"
    img = render_app_logo_badge(logo_svg, size=512)
    return save_multi_size_ico(img, output)


if __name__ == "__main__":
    generated = main()
    print(f"Generated {generated}")
