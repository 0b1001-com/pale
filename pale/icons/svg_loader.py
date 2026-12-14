"""SVG rasterization using bundled ``PySide6.QtSvg`` with optional ``cairosvg`` fallback."""

from __future__ import annotations

import io
import os
import re
from pathlib import Path

from PIL import Image


def _ensure_qt_app():
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is None:
        if "QT_QPA_PLATFORM" not in os.environ:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        app = QGuiApplication([])
    return app


def _apply_current_color(svg_text: str, color_hex: str | None) -> bytes:
    if color_hex:
        svg_text = re.sub(r"currentColor", color_hex, svg_text, flags=re.IGNORECASE)
    return svg_text.encode("utf-8")


def render_svg_to_rgba(
    svg_path: Path,
    size: int = 512,
    color_hex: str | None = None,
) -> Image.Image:
    """Rasterize an SVG file into a transparent square ``RGBA`` Pillow image.

    Preserves the SVG's aspect ratio, centered inside a ``size x size`` canvas.
    """
    svg_text = svg_path.read_text(encoding="utf-8")
    svg_bytes = _apply_current_color(svg_text, color_hex)

    try:
        from PySide6.QtCore import QByteArray, QRectF, Qt
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer

        _ensure_qt_app()
        renderer = QSvgRenderer(QByteArray(svg_bytes))
        if not renderer.isValid():
            raise ValueError(f"Invalid SVG file: {svg_path}")

        qimage = QImage(size, size, QImage.Format.Format_RGBA8888)
        qimage.fill(Qt.GlobalColor.transparent)

        default_size = renderer.defaultSize()
        if default_size.width() > 0 and default_size.height() > 0:
            src_w = float(default_size.width())
            src_h = float(default_size.height())
            scale = min(size / src_w, size / src_h)
            draw_w = src_w * scale
            draw_h = src_h * scale
            target = QRectF((size - draw_w) / 2.0, (size - draw_h) / 2.0, draw_w, draw_h)
        else:
            target = QRectF(0.0, 0.0, float(size), float(size))

        painter = QPainter(qimage)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter, target)
        painter.end()

        raw_ptr = qimage.constBits()
        buf = bytes(raw_ptr)[: qimage.sizeInBytes()]
        img = Image.frombuffer("RGBA", (size, size), buf, "raw", "RGBA", qimage.bytesPerLine(), 1)
        return img.copy()
    except ImportError:
        try:
            import cairosvg
        except ImportError as exc:
            raise RuntimeError(
                "Neither PySide6.QtSvg nor cairosvg is available to render SVG files."
            ) from exc

        png_bytes = cairosvg.svg2png(
            bytestring=svg_bytes,
            output_width=size,
            output_height=size,
        )
        with Image.open(io.BytesIO(png_bytes)) as loaded:
            return loaded.convert("RGBA")
