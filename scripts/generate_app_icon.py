"""Generate Pale's multi-resolution Windows application icon from pale/assets/pale_symbol_logo.svg."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtSvg import QSvgRenderer

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pale.icons.ico_writer import WINDOWS_ICO_SIZES, save_frames_as_ico
from pale.icons.svg_loader import _ensure_qt_app


def render_app_logo_badge(logo_svg: Path, size: int = 512) -> Image.Image:
    """Render ``pale_symbol_logo.svg`` centered inside a rounded ``#000000`` square tile."""
    _ensure_qt_app()

    svg_text = logo_svg.read_text(encoding="utf-8")
    if size <= 32:
        svg_text = re.sub(r'stroke-width="7"', 'stroke-width="11"', svg_text)
    elif size <= 48:
        svg_text = re.sub(r'stroke-width="7"', 'stroke-width="9"', svg_text)

    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError(f"Invalid app icon SVG: {logo_svg}")

    qimg = QImage(size, size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    radius = max(2.0, size * 0.1875)
    tile_path = QPainterPath()
    tile_path.addRoundedRect(QRectF(0.0, 0.0, float(size), float(size)), radius, radius)

    painter.fillPath(tile_path, QColor("#000000"))

    painter.save()
    painter.setClipPath(tile_path)
    default_sz = renderer.defaultSize()
    box = size * 0.94
    if default_sz.width() > 0 and default_sz.height() > 0:
        scale = min(box / default_sz.width(), box / default_sz.height())
        dw = default_sz.width() * scale
        dh = default_sz.height() * scale
    else:
        dw = box
        dh = box
    target = QRectF((size - dw) / 2.0, (size - dh) / 2.0, dw, dh)
    renderer.render(painter, target)
    painter.restore()
    painter.end()

    raw_ptr = qimg.constBits()
    buf = bytes(raw_ptr)[: qimg.sizeInBytes()]
    return Image.frombuffer("RGBA", (size, size), buf, "raw", "RGBA", qimg.bytesPerLine(), 1).copy()


def main() -> Path:
    logo_svg = ROOT_DIR / "pale" / "assets" / "pale_symbol_logo.svg"
    output = ROOT_DIR / "pale" / "assets" / "app_icon.ico"
    frames = [render_app_logo_badge(logo_svg, size=w) for w, _h in WINDOWS_ICO_SIZES]
    return save_frames_as_ico(frames, output)


if __name__ == "__main__":
    generated = main()
    print(f"Generated {generated}")
