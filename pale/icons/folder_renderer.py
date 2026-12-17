"""Vector-crisp Windows 11 Fluent Design folder icon renderer with style and text support."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageFilter
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen

from pale.config.palettes import hex_to_rgb
from pale.core.models import CustomizationSpec, IconMode, TintMode
from pale.icons.image_loader import fit_image_in_box, load_image_rgba
from pale.icons.library import IconLibrary
from pale.icons.svg_loader import _ensure_qt_app, render_svg_to_rgba


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(ch: int) -> float:
        c = ch / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _auto_contrast_hex(bg_rgb: tuple[int, int, int]) -> str:
    return "#1E242B" if _relative_luminance(bg_rgb) > 0.36 else "#FFFFFF"


def _adjust_hsl(qcol: QColor, l_delta: float, s_mult: float = 1.0) -> QColor:
    """Adjust HSL lightness and saturation while safely clamping achromatic hues."""
    h, s, l, _a = qcol.getHslF()
    hue = 0.0 if h < 0.0 else h
    sat = max(0.0, min(1.0, s * s_mult))
    lig = max(0.0, min(1.0, l + l_delta))
    out = QColor()
    out.setHslF(hue, sat, lig, 1.0)
    return out


def _derive_style_colors(
    color_hex: str,
    folder_style: str,
) -> tuple[QColor, QColor, QColor, QColor, QColor]:
    """Return ``(back_top, back_bottom, flap_top, flap_bottom, rim)`` vector colors."""
    base = QColor(color_hex)
    _h, _s, l, _a = base.getHslF()
    very_dark = l < 0.12
    very_light = l > 0.90

    if folder_style == "soft":
        soft_base = _adjust_hsl(base, +0.10 if not very_light else -0.04, 0.80)
        back_top = _adjust_hsl(soft_base, +0.08 if very_dark else -0.06, 0.95)
        back_bot = _adjust_hsl(soft_base, +0.03 if very_dark else -0.13, 0.95)
        flap_top = _adjust_hsl(soft_base, +0.09 if not very_light else 0.0, 0.96)
        flap_bot = _adjust_hsl(soft_base, -0.02 if not very_dark else +0.02, 1.02)
        rim = _adjust_hsl(soft_base, +0.14 if very_dark else (-0.18 if very_light else -0.12), 1.04)
        return back_top, back_bot, flap_top, flap_bot, rim

    if folder_style == "solid":
        back_color = _adjust_hsl(base, +0.14 if very_dark else (-0.18 if very_light else -0.13), 1.04)
        front_color = base
        rim = _adjust_hsl(base, +0.20 if very_dark else (-0.22 if very_light else -0.16), 1.05)
        return back_color, back_color, front_color, front_color, rim

    # classic & tilted: vibrant, luminous Windows 11 HSL shading
    if very_dark:
        back_top = _adjust_hsl(base, +0.16, 1.0)
        back_bot = _adjust_hsl(base, +0.10, 1.0)
        flap_top = _adjust_hsl(base, +0.06, 1.0)
        flap_bot = base
        rim = _adjust_hsl(base, +0.22, 1.0)
    elif very_light:
        back_top = _adjust_hsl(base, -0.14, 1.05)
        back_bot = _adjust_hsl(base, -0.22, 1.05)
        flap_top = base
        flap_bot = _adjust_hsl(base, -0.08, 1.05)
        rim = _adjust_hsl(base, -0.24, 1.08)
    else:
        back_top = _adjust_hsl(base, -0.05, 1.08)
        back_bot = _adjust_hsl(base, -0.14, 1.06)
        flap_top = _adjust_hsl(base, +0.11, 1.02)
        flap_bot = _adjust_hsl(base, -0.04, 1.06)
        rim = _adjust_hsl(base, -0.17, 1.10)
    return back_top, back_bot, flap_top, flap_bot, rim


def _build_back_plate_path(
    left: float,
    right: float,
    back_top: float,
    shoulder_y: float,
    bottom: float,
    radius: float,
    tab_radius: float,
) -> QPainterPath:
    """Build a smooth folder back plate with a notch-free slanted tab."""
    w = right - left
    tab_x1 = left + w * 0.34
    tab_x2 = left + w * 0.44
    path = QPainterPath()
    path.moveTo(left + tab_radius, back_top)
    path.lineTo(tab_x1 - tab_radius * 0.5, back_top)
    path.quadTo(
        tab_x1 + tab_radius * 0.15,
        back_top,
        tab_x1 + tab_radius * 0.55,
        back_top + (shoulder_y - back_top) * 0.45,
    )
    path.lineTo(tab_x2 - tab_radius * 0.45, shoulder_y - (shoulder_y - back_top) * 0.2)
    path.quadTo(tab_x2, shoulder_y, tab_x2 + tab_radius * 0.6, shoulder_y)
    path.lineTo(right - radius, shoulder_y)
    path.quadTo(right, shoulder_y, right, shoulder_y + radius)
    path.lineTo(right, bottom - radius)
    path.quadTo(right, bottom, right - radius, bottom)
    path.lineTo(left + radius, bottom)
    path.quadTo(left, bottom, left, bottom - radius)
    path.lineTo(left, back_top + tab_radius)
    path.quadTo(left, back_top, left + tab_radius, back_top)
    path.closeSubpath()
    return path


def _build_rounded_quad_path(
    tl: QPointF,
    tr: QPointF,
    br: QPointF,
    bl: QPointF,
    radius: float,
) -> QPainterPath:
    """Build a clean antialiased quad path with rounded corners and no blur masks."""
    def _lerp(p1: QPointF, p2: QPointF, dist: float) -> QPointF:
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        length = max(1e-6, (dx * dx + dy * dy) ** 0.5)
        t = min(0.45, dist / length)
        return QPointF(p1.x() + dx * t, p1.y() + dy * t)

    path = QPainterPath()
    path.moveTo(_lerp(tl, tr, radius))
    path.lineTo(_lerp(tr, tl, radius))
    path.quadTo(tr, _lerp(tr, br, radius))
    path.lineTo(_lerp(br, tr, radius))
    path.quadTo(br, _lerp(br, bl, radius))
    path.lineTo(_lerp(bl, br, radius))
    path.quadTo(bl, _lerp(bl, tl, radius))
    path.lineTo(_lerp(tl, bl, radius))
    path.quadTo(tl, _lerp(tl, tr, radius))
    path.closeSubpath()
    return path


def _build_classic_flap_path(
    left: float,
    right: float,
    flap_top_left: float,
    flap_top_right: float,
    bottom: float,
    radius: float,
) -> QPainterPath:
    """Build the Windows 11 stepped front flap with a smooth Bezier shoulder."""
    w = right - left
    step_x1 = left + w * 0.35
    step_x2 = left + w * 0.45
    path = QPainterPath()
    path.moveTo(left + radius, flap_top_left)
    path.lineTo(step_x1 - radius * 0.3, flap_top_left)
    path.cubicTo(
        step_x1 + w * 0.03,
        flap_top_left,
        step_x2 - w * 0.03,
        flap_top_right,
        step_x2 + radius * 0.3,
        flap_top_right,
    )
    path.lineTo(right - radius, flap_top_right)
    path.quadTo(right, flap_top_right, right, flap_top_right + radius)
    path.lineTo(right, bottom - radius)
    path.quadTo(right, bottom, right - radius, bottom)
    path.lineTo(left + radius, bottom)
    path.quadTo(left, bottom, left, bottom - radius)
    path.lineTo(left, flap_top_left + radius)
    path.quadTo(left, flap_top_left, left + radius, flap_top_left)
    path.closeSubpath()
    return path


def _draw_fluent_folder_base(
    canvas_size: int,
    color_hex: str,
    folder_style: str = "tilted",
) -> Image.Image:
    """Render a pixel-snapped vector Windows 11 folder directly at ``canvas_size``."""
    _ensure_qt_app()

    qimg = QImage(canvas_size, canvas_size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    s = float(canvas_size)
    left = float(round(s * 0.045))
    right = s - left
    back_top = float(round(s * 0.14))
    shoulder_y = float(round(s * 0.24))
    bottom = float(round(s * 0.895))
    w = right - left

    radius = max(2.0, s * (0.08 if folder_style == "soft" else 0.055))
    tab_radius = max(1.5, s * (0.065 if folder_style == "soft" else 0.05))
    back_top_c, back_bot_c, flap_top_c, flap_bot_c, rim_c = _derive_style_colors(
        color_hex, folder_style
    )

    # 1. Back plate + smooth folder tab
    back_right = right - (round(s * 0.025) if folder_style == "tilted" else 0.0)
    back_path = _build_back_plate_path(
        left=left,
        right=back_right,
        back_top=back_top,
        shoulder_y=shoulder_y,
        bottom=bottom,
        radius=radius,
        tab_radius=tab_radius,
    )
    if folder_style == "solid":
        painter.fillPath(back_path, back_top_c)
    else:
        back_grad = QLinearGradient(0.0, back_top, 0.0, bottom)
        back_grad.setColorAt(0.0, back_top_c)
        back_grad.setColorAt(1.0, back_bot_c)
        painter.fillPath(back_path, back_grad)

    # 2. Clean document sheet peeking in the tilted style (crisp vector rect, no blur)
    if folder_style == "tilted":
        doc_margin = max(2.0, round(s * 0.05))
        doc_top = float(round(shoulder_y + s * 0.02))
        doc_rect = QRectF(
            left + doc_margin,
            doc_top,
            max(4.0, (back_right - doc_margin) - (left + doc_margin)),
            max(4.0, (bottom - doc_top) * 0.35),
        )
        doc_path = QPainterPath()
        doc_path.addRoundedRect(doc_rect, max(1.5, radius * 0.45), max(1.5, radius * 0.45))
        painter.fillPath(doc_path, QColor(246, 245, 242, 238))

    # 3. Front flap path per style
    if folder_style == "tilted":
        flap_top_l = float(round(s * 0.29))
        flap_top_r = float(round(s * 0.325))
        flap_path = _build_rounded_quad_path(
            tl=QPointF(left + round(s * 0.028), flap_top_l),
            tr=QPointF(right, flap_top_r),
            br=QPointF(right - round(s * 0.015), bottom),
            bl=QPointF(left + round(s * 0.01), bottom),
            radius=max(2.0, radius * 0.9),
        )
        grad_top_y = flap_top_l
    elif folder_style == "classic":
        flap_top_l = float(round(s * 0.295))
        flap_top_r = float(round(s * 0.255))
        flap_path = _build_classic_flap_path(
            left=left,
            right=right,
            flap_top_left=flap_top_l,
            flap_top_right=flap_top_r,
            bottom=bottom,
            radius=radius,
        )
        grad_top_y = flap_top_r
    else:
        # soft & solid: clean straight rounded front flap
        flap_top = float(round(s * (0.28 if folder_style == "soft" else 0.27)))
        flap_path = QPainterPath()
        flap_path.addRoundedRect(QRectF(left, flap_top, w, bottom - flap_top), radius, radius)
        grad_top_y = flap_top

    # 4. Fill front flap + crisp highlights & rims inside clip
    if folder_style == "solid":
        painter.fillPath(flap_path, flap_top_c)
        rim_h = max(1.0, s * 0.022)
        painter.save()
        painter.setClipPath(flap_path)
        painter.fillRect(QRectF(left, bottom - rim_h, w, rim_h), rim_c)
        painter.restore()
    else:
        flap_grad = QLinearGradient(0.0, grad_top_y, 0.0, bottom)
        flap_grad.setColorAt(0.0, flap_top_c)
        flap_grad.setColorAt(0.92, flap_bot_c)
        flap_grad.setColorAt(1.0, rim_c)

        painter.save()
        painter.setClipPath(flap_path)
        painter.fillPath(flap_path, flap_grad)

        # Crisp bottom rim bar
        rim_h = max(1.0, s * (0.020 if folder_style == "soft" else 0.028))
        painter.fillRect(QRectF(left, bottom - rim_h, w, rim_h), rim_c)

        # Crisp inner top specular sheen
        hl_alpha = 90 if folder_style == "soft" else 125
        hl_pen = QPen(QColor(255, 255, 255, hl_alpha), max(1.0, s * 0.012))
        painter.setPen(hl_pen)
        painter.drawPath(flap_path)
        painter.restore()

    painter.end()

    raw_ptr = qimg.constBits()
    buf = bytes(raw_ptr)[: qimg.sizeInBytes()]
    return Image.frombuffer("RGBA", (canvas_size, canvas_size), buf, "raw", "RGBA", qimg.bytesPerLine(), 1).copy()


def _tint_rgba_image(image: Image.Image, tint_hex: str) -> Image.Image:
    r, g, b = hex_to_rgb(tint_hex)
    alpha = image.getchannel("A")
    tinted = Image.new("RGBA", image.size, (r, g, b, 255))
    tinted.putalpha(alpha)
    return tinted


def _resolve_symbol_image(
    spec: CustomizationSpec,
    render_box: int,
    library: IconLibrary,
    folder_rgb: tuple[int, int, int],
) -> Image.Image | None:
    tint_hex: str | None = None
    if spec.tint_mode == TintMode.AUTO:
        tint_hex = _auto_contrast_hex(folder_rgb)
    elif spec.tint_mode == TintMode.CUSTOM:
        tint_hex = spec.tint_color_hex

    if spec.icon_source:
        src_path = Path(spec.icon_source)
        if not src_path.exists():
            return None
        if src_path.suffix.lower() == ".svg":
            svg_color = tint_hex if spec.tint_mode != TintMode.ORIGINAL else "#1E242B"
            return render_svg_to_rgba(src_path, size=render_box, color_hex=svg_color)
        img = load_image_rgba(src_path, target_size=render_box)
        if spec.tint_mode == TintMode.CUSTOM and tint_hex:
            return _tint_rgba_image(img, tint_hex)
        return img

    if spec.builtin_icon_id:
        entry = library.get(spec.builtin_icon_id)
        if entry is None:
            return None
        svg_color = tint_hex if tint_hex else "#1E242B"
        return render_svg_to_rgba(entry.svg_path, size=render_box, color_hex=svg_color)

    return None


def _add_subtle_symbol_shadow(symbol: Image.Image) -> Image.Image:
    if min(symbol.size) <= 48:
        return symbol
    alpha = symbol.getchannel("A")
    shadow_alpha = alpha.point(lambda p: int(p * 0.18))
    blur_px = max(1.0, symbol.size[0] * 0.005)
    shadow = Image.new("RGBA", symbol.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 255), (0, max(1, int(round(blur_px * 0.6)))), shadow_alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=blur_px))
    return Image.alpha_composite(shadow, symbol)


def _render_text_layer(
    target_size: int,
    spec: CustomizationSpec,
    folder_rgb: tuple[int, int, int],
) -> Image.Image | None:
    """Render custom folder text onto a transparent ``RGBA`` canvas using Qt's font engine."""
    text = spec.text_content.strip()
    if not text:
        return None

    from pale.ui.fonts import load_bundled_fonts

    _ensure_qt_app()
    load_bundled_fonts()

    render_sz = target_size if target_size >= 64 else target_size * 4

    qimg = QImage(render_sz, render_sz, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)

    pixel_size = max(8, int(round((spec.text_size / 16.0) * (render_sz * 0.095))))
    font = QFont(spec.text_font)
    font.setPixelSize(pixel_size)
    font.setBold(spec.text_bold)

    text_hex = spec.text_color_hex or _auto_contrast_hex(folder_rgb)

    flap_left = render_sz * 0.14
    flap_top = render_sz * 0.34
    flap_w = render_sz * 0.72
    flap_h = render_sz * 0.48
    dx = render_sz * (spec.text_offset_x / 100.0)
    dy = render_sz * (spec.text_offset_y / 100.0)

    rect = QRectF(flap_left + dx, flap_top + dy, flap_w, flap_h)

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setFont(font)
    painter.setPen(QColor(text_hex))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
    painter.end()

    raw_ptr = qimg.constBits()
    buf = bytes(raw_ptr)[: qimg.sizeInBytes()]
    layer = Image.frombuffer("RGBA", (render_sz, render_sz), buf, "raw", "RGBA", qimg.bytesPerLine(), 1).copy()
    if render_sz != target_size:
        return layer.resize((target_size, target_size), Image.Resampling.LANCZOS)
    return layer


def render_folder_image(
    spec: CustomizationSpec,
    size: int = 512,
    library: IconLibrary | None = None,
    fast_preview: bool = False,
) -> Image.Image:
    """Render a customized folder icon cleanly at ``size`` as a square ``RGBA`` Pillow Image."""
    _ = fast_preview
    lib = library or IconLibrary()
    work_size = max(16, int(size))
    folder_rgb = hex_to_rgb(spec.color_hex)

    if spec.mode == IconMode.REPLACE:
        canvas = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        symbol = _resolve_symbol_image(spec, work_size, lib, (255, 255, 255))
        if symbol is None:
            return _draw_fluent_folder_base(work_size, spec.color_hex, spec.folder_style)
        pad_px = int(round(work_size * (spec.padding / 100.0)))
        usable = max(8, int(round((work_size - 2 * pad_px) * spec.scale)))
        fitted = fit_image_in_box(symbol, usable, padding_px=0)
        cx = (work_size - usable) // 2 + int(round(work_size * (spec.offset_x / 100.0)))
        cy = (work_size - usable) // 2 + int(round(work_size * (spec.offset_y / 100.0)))
        canvas.alpha_composite(fitted, (cx, cy))
        return canvas

    canvas = _draw_fluent_folder_base(work_size, spec.color_hex, spec.folder_style)
    if spec.mode == IconMode.BADGE:
        flap_center_x = work_size // 2
        flap_center_y = int(round(work_size * 0.585))
        flap_width = int(round(work_size * 0.84))
        flap_height = int(round(work_size * 0.55))

        pad_px = int(round(min(flap_width, flap_height) * (spec.padding / 100.0)))
        max_box = max(8, min(flap_width, flap_height) - pad_px * 2)
        badge_size = max(8, int(round(max_box * spec.scale)))

        symbol = _resolve_symbol_image(spec, badge_size, lib, folder_rgb)
        if symbol is not None:
            fitted = fit_image_in_box(symbol, badge_size, padding_px=0)
            fitted = _add_subtle_symbol_shadow(fitted)
            x = flap_center_x - badge_size // 2 + int(round(work_size * (spec.offset_x / 100.0)))
            y = flap_center_y - badge_size // 2 + int(round(work_size * (spec.offset_y / 100.0)))
            canvas.alpha_composite(fitted, (x, y))

    text_layer = _render_text_layer(work_size, spec, folder_rgb)
    if text_layer is not None:
        canvas = Image.alpha_composite(canvas, text_layer)

    return canvas
