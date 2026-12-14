"""Helper conversions between Pillow RGBA Images and Qt QPixmap/QIcon."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPixmap

from pale.icons.svg_loader import render_svg_to_rgba


def pil_to_qpixmap(image: Image.Image) -> QPixmap:
    """Convert an ``RGBA`` Pillow image to a ``QPixmap``."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    return QPixmap.fromImage(qimg)


def render_brand_logo_pixmap(logo_svg: Path, size: int = 32) -> QPixmap:
    """Render ``pale_logo.svg`` onto a crisp rounded-square maroon badge ``QPixmap``."""
    work = max(128, size * 4)
    canvas = Image.new("RGBA", (work, work), (0, 0, 0, 0))
    mask = Image.new("L", (work, work), 0)
    radius = max(4, int(round(work * 0.2)))
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, work - 1, work - 1], radius=radius, fill=255)

    tile = Image.new("RGBA", (work, work), (0x80, 0x00, 0x00, 255))
    canvas.paste(tile, (0, 0), mask)

    svg_size = int(round(work * 0.92))
    logo_img = render_svg_to_rgba(logo_svg, size=svg_size)
    centered = Image.new("RGBA", (work, work), (0, 0, 0, 0))
    offset = (work - svg_size) // 2
    centered.paste(logo_img, (offset, offset), logo_img)
    canvas.paste(centered, (0, 0), mask)

    final_img = canvas.resize((size, size), Image.Resampling.LANCZOS)
    return pil_to_qpixmap(final_img)


def svg_to_qicon(svg_path: Path, size: int = 24, color_hex: str = "#1A1A1A") -> QIcon:
    """Render an SVG file into a crisp ``QIcon`` tinted to ``color_hex``."""
    img = render_svg_to_rgba(svg_path, size=size, color_hex=color_hex)
    pixmap = pil_to_qpixmap(img)
    return QIcon(pixmap)


def scaled_pixmap(pixmap: QPixmap, size: int) -> QPixmap:
    """Scale a ``QPixmap`` smoothly into a square of ``size x size``."""
    return pixmap.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
