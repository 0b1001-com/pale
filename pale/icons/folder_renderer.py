"""Supersampled Windows 11 Fluent Design folder icon renderer with style and text support."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from pale.config.palettes import hex_to_rgb
from pale.core.models import CustomizationSpec, IconMode, TintMode
from pale.icons.image_loader import fit_image_in_box, load_image_rgba
from pale.icons.library import IconLibrary
from pale.icons.svg_loader import _ensure_qt_app, render_svg_to_rgba


def _clamp_rgb(r: float, g: float, b: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(round(r)))),
        max(0, min(255, int(round(g)))),
        max(0, min(255, int(round(b)))),
    )


def _mix_rgb(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return _clamp_rgb(
        c1[0] * (1.0 - t) + c2[0] * t,
        c1[1] * (1.0 - t) + c2[1] * t,
        c1[2] * (1.0 - t) + c2[2] * t,
    )


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(ch: int) -> float:
        c = ch / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _auto_contrast_hex(bg_rgb: tuple[int, int, int]) -> str:
    return "#1E242B" if _relative_luminance(bg_rgb) > 0.36 else "#FFFFFF"


def _vertical_gradient(
    width: int,
    height: int,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
) -> Image.Image:
    buf = bytearray()
    denom = max(1, height - 1)
    for y in range(height):
        t = y / denom
        r, g, b = _mix_rgb(top_rgb, bottom_rgb, t)
        buf.extend((r, g, b, 255))
    strip = Image.frombytes("RGBA", (1, height), bytes(buf))
    return strip.resize((width, height), Image.Resampling.BILINEAR)


def _draw_rounded_polygon(
    mask: Image.Image,
    points: list[tuple[float, float]],
    corner_radius: int,
) -> None:
    """Draw a filled polygon with softly rounded corners onto an ``L`` mask."""
    draw = ImageDraw.Draw(mask)
    draw.polygon(points, fill=255)
    if corner_radius > 1:
        draw.line([*points, points[0]], fill=255, width=corner_radius * 2, joint="curve")
        for px, py in points:
            draw.ellipse(
                [px - corner_radius, py - corner_radius, px + corner_radius, py + corner_radius],
                fill=255,
            )


def _draw_back_plate(
    canvas_size: int,
    left: int,
    right: int,
    back_top: int,
    shoulder_y: int,
    bottom: int,
    radius: int,
    tab_right: int,
    tab_step_x: int,
    back_color: tuple[int, int, int],
) -> Image.Image:
    back_mask = Image.new("L", (canvas_size, canvas_size), 0)
    bd = ImageDraw.Draw(back_mask)
    bd.rounded_rectangle([left, shoulder_y, right, bottom], radius=radius, fill=255)
    bd.rounded_rectangle([left, back_top, tab_right, shoulder_y + radius], radius=radius, fill=255)
    bd.polygon(
        [
            (tab_right - int(round(canvas_size * 0.02)), back_top),
            (tab_right + tab_step_x, shoulder_y),
            (tab_right + tab_step_x, shoulder_y + radius),
            (tab_right - int(round(canvas_size * 0.02)), shoulder_y + radius),
        ],
        fill=255,
    )
    back_layer = Image.new("RGBA", (canvas_size, canvas_size), (*back_color, 255))
    out = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    out.paste(back_layer, (0, 0), back_mask)
    return out


def _draw_fluent_folder_base(
    canvas_size: int,
    color_hex: str,
    folder_style: str = "tilted",
) -> Image.Image:
    """Draw a Windows 11 folder in one of 4 distinct styles: tilted, classic, soft, or solid."""
    base_rgb = hex_to_rgb(color_hex)
    lum = _relative_luminance(base_rgb)

    if folder_style == "soft":
        eff_rgb = _mix_rgb(base_rgb, (255, 255, 255), 0.28)
        eff_lum = _relative_luminance(eff_rgb)
        back_color = _mix_rgb(eff_rgb, (0, 0, 0), 0.14)
        front_top = _mix_rgb(eff_rgb, (255, 255, 255), 0.22)
        front_bottom = _mix_rgb(eff_rgb, (0, 0, 0), 0.05)
        border_rgb = _mix_rgb(eff_rgb, (0, 0, 0), 0.18 if eff_lum > 0.2 else 0.08)
    elif folder_style == "solid":
        back_color = _mix_rgb(base_rgb, (0, 0, 0), 0.22 if lum > 0.15 else 0.10)
        front_top = base_rgb
        front_bottom = _mix_rgb(base_rgb, (0, 0, 0), 0.04)
        border_rgb = _mix_rgb(base_rgb, (0, 0, 0), 0.26 if lum > 0.2 else 0.10)
    else:
        back_color = _mix_rgb(base_rgb, (0, 0, 0), 0.24 if lum > 0.15 else 0.08)
        if lum < 0.06:
            back_color = _mix_rgb(base_rgb, (255, 255, 255), 0.12)
        front_top = _mix_rgb(base_rgb, (255, 255, 255), 0.14 if lum < 0.85 else 0.05)
        front_bottom = _mix_rgb(base_rgb, (0, 0, 0), 0.10 if lum > 0.18 else 0.02)
        border_rgb = _mix_rgb(base_rgb, (0, 0, 0), 0.32 if lum > 0.25 else 0.12)
        if lum < 0.08:
            border_rgb = _mix_rgb(base_rgb, (255, 255, 255), 0.24)

    s = float(canvas_size)
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))

    left = int(round(s * 0.07))
    right = int(round(s * 0.93))
    back_top = int(round(s * 0.16))
    bottom = int(round(s * 0.86))
    radius = max(4, int(round(s * (0.075 if folder_style == "soft" else 0.055))))

    tab_right = int(round(s * 0.43))
    tab_step_x = int(round(s * 0.08))
    flap_top = int(round(s * (0.295 if folder_style == "tilted" else 0.29)))
    shoulder_y = int(round(s * 0.245))

    # 1. Soft drop shadow (omitted/lighter for solid style)
    if folder_style != "solid":
        shadow_mask = Image.new("L", (canvas_size, canvas_size), 0)
        sd = ImageDraw.Draw(shadow_mask)
        sd.rounded_rectangle(
            [left, int(round(s * 0.26)), right, bottom + int(round(s * 0.02))],
            radius=radius,
            fill=52 if folder_style == "soft" else 75,
        )
        shadow_blurred = shadow_mask.filter(ImageFilter.GaussianBlur(radius=max(2, s * 0.025)))
        shadow_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        shadow_layer.paste((0, 0, 0, 255), (0, 0), shadow_blurred)
        canvas = Image.alpha_composite(canvas, shadow_layer)

    # 2. Back plate + folder tab
    back_layer = _draw_back_plate(
        canvas_size,
        left=left,
        right=right - (int(round(s * 0.02)) if folder_style == "tilted" else 0),
        back_top=back_top,
        shoulder_y=shoulder_y,
        bottom=bottom,
        radius=radius,
        tab_right=tab_right,
        tab_step_x=tab_step_x,
        back_color=back_color,
    )
    canvas = Image.alpha_composite(canvas, back_layer)

    # 3. Subtle document sheet peeking between back plate and front flap (classic & tilted)
    if folder_style in ("tilted", "classic"):
        paper_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        pd = ImageDraw.Draw(paper_layer)
        paper_margin = int(round(s * 0.055))
        pd.rounded_rectangle(
            [
                left + paper_margin,
                shoulder_y + int(round(s * 0.015)),
                right - paper_margin - (int(round(s * 0.02)) if folder_style == "tilted" else 0),
                flap_top + int(round(s * 0.09)),
            ],
            radius=max(2, radius // 2),
            fill=(255, 255, 255, 195),
        )
        canvas = Image.alpha_composite(canvas, paper_layer)

    # 4. Crease shadow right above front flap
    if folder_style != "solid":
        crease = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        cd = ImageDraw.Draw(crease)
        cd.rounded_rectangle(
            [left, flap_top - int(round(s * 0.012)), right, flap_top + int(round(s * 0.05))],
            radius=radius,
            fill=(0, 0, 0, 24 if folder_style == "soft" else 38),
        )
        crease = crease.filter(ImageFilter.GaussianBlur(radius=max(1, s * 0.008)))
        canvas = Image.alpha_composite(canvas, crease)

    # 5. Front flap geometry (tilted/angled open flap vs straight rounded flap)
    flap_mask = Image.new("L", (canvas_size, canvas_size), 0)
    if folder_style == "tilted":
        # Open tilted front flap matching the primary mockup folder silhouette
        pad_r = max(4, int(round(s * 0.032)))
        tl = (left + int(round(s * 0.045)), flap_top + int(round(s * 0.012)))
        tr = (right - int(round(s * 0.005)), flap_top + int(round(s * 0.048)))
        br = (right - int(round(s * 0.032)), bottom - int(round(s * 0.015)))
        bl = (left + int(round(s * 0.018)), bottom - int(round(s * 0.015)))
        inner_pts = [
            (tl[0] + pad_r, tl[1] + pad_r),
            (tr[0] - pad_r, tr[1] + pad_r),
            (br[0] - pad_r, br[1] - pad_r),
            (bl[0] + pad_r, bl[1] - pad_r),
        ]
        _draw_rounded_polygon(flap_mask, inner_pts, corner_radius=pad_r)
    else:
        fd = ImageDraw.Draw(flap_mask)
        fd.rounded_rectangle([left, flap_top, right, bottom], radius=radius, fill=255)

    gradient = _vertical_gradient(canvas_size, canvas_size, front_top, front_bottom)
    flap_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    flap_layer.paste(gradient, (0, 0), flap_mask)
    canvas = Image.alpha_composite(canvas, flap_layer)

    # 6. Top specular edge highlight
    if folder_style != "solid":
        highlight_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        hd = ImageDraw.Draw(highlight_layer)
        stroke_w = max(1, int(round(s * 0.006)))
        if folder_style == "tilted":
            hd.line(
                [
                    (left + int(round(s * 0.065)), flap_top + int(round(s * 0.014))),
                    (right - int(round(s * 0.025)), flap_top + int(round(s * 0.050))),
                ],
                fill=(255, 255, 255, 115),
                width=stroke_w,
            )
        else:
            hd.rounded_rectangle(
                [left + stroke_w, flap_top + stroke_w, right - stroke_w, bottom - stroke_w],
                radius=max(2, radius - stroke_w),
                outline=(255, 255, 255, 95),
                width=stroke_w,
            )
            hl_fade = Image.new("L", (canvas_size, canvas_size), 0)
            hld = ImageDraw.Draw(hl_fade)
            hld.rectangle([0, flap_top, canvas_size, flap_top + int(round(s * 0.14))], fill=255)
            hl_alpha = highlight_layer.getchannel("A")
            highlight_layer.putalpha(ImageChops.multiply(hl_alpha, hl_fade))
        canvas = Image.alpha_composite(canvas, highlight_layer)

    # 7. Crisp subtle border around front flap
    outline_layer = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    od = ImageDraw.Draw(outline_layer)
    if folder_style == "tilted":
        # Derive clean outline from flap_mask edge
        kernel = 5 if canvas_size >= 1024 else 3
        dilated = flap_mask.filter(ImageFilter.MaxFilter(kernel))
        edge_alpha = ImageChops.subtract(dilated, flap_mask)
        edge_alpha = edge_alpha.point(lambda p: int(p * 0.35))
        outline_layer.paste((*border_rgb, 255), (0, 0), edge_alpha)
    else:
        od.rounded_rectangle(
            [left, flap_top, right, bottom],
            radius=radius,
            outline=(*border_rgb, 90 if folder_style == "soft" else 110),
            width=max(1, int(round(s * 0.0045))),
        )
    canvas = Image.alpha_composite(canvas, outline_layer)

    return canvas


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


def _add_subtle_symbol_shadow(symbol: Image.Image, blur_px: float) -> Image.Image:
    alpha = symbol.getchannel("A")
    shadow_alpha = alpha.point(lambda p: int(p * 0.28))
    shadow = Image.new("RGBA", symbol.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 255), (0, max(1, int(round(blur_px * 0.6)))), shadow_alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(1.0, blur_px)))
    return Image.alpha_composite(shadow, symbol)


def _render_text_layer(
    work_size: int,
    spec: CustomizationSpec,
    folder_rgb: tuple[int, int, int],
) -> Image.Image | None:
    """Render custom folder text onto a transparent ``RGBA`` canvas using Qt's font engine."""
    text = spec.text_content.strip()
    if not text:
        return None

    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter

    from pale.ui.fonts import load_bundled_fonts

    _ensure_qt_app()
    load_bundled_fonts()

    qimg = QImage(work_size, work_size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)

    # Map UI text_size (8..72, default 16) proportionally onto the 512px folder front flap
    pixel_size = max(14, int(round((spec.text_size / 16.0) * (work_size * 0.095))))
    font = QFont(spec.text_font)
    font.setPixelSize(pixel_size)
    font.setBold(spec.text_bold)

    text_hex = spec.text_color_hex or _auto_contrast_hex(folder_rgb)

    flap_left = work_size * 0.14
    flap_top = work_size * 0.34
    flap_w = work_size * 0.72
    flap_h = work_size * 0.48
    dx = work_size * (spec.text_offset_x / 100.0)
    dy = work_size * (spec.text_offset_y / 100.0)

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
    return Image.frombuffer("RGBA", (work_size, work_size), buf, "raw", "RGBA", qimg.bytesPerLine(), 1).copy()


def render_folder_image(
    spec: CustomizationSpec,
    size: int = 512,
    library: IconLibrary | None = None,
    fast_preview: bool = False,
) -> Image.Image:
    """Render a customized folder icon as a square ``RGBA`` Pillow Image.

    Internally renders at a supersampled resolution (at least 512px) for ``.ico``
    export, or at ``max(256, size)`` when ``fast_preview=True`` for responsive UI updates.
    """
    lib = library or IconLibrary()
    if fast_preview:
        work_size = max(256, size)
    else:
        work_size = max(1024, size * 2)
    folder_rgb = hex_to_rgb(spec.color_hex)

    if spec.mode == IconMode.REPLACE:
        canvas = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        symbol = _resolve_symbol_image(spec, work_size, lib, (255, 255, 255))
        if symbol is None:
            canvas = _draw_fluent_folder_base(work_size, spec.color_hex, spec.folder_style)
        else:
            pad_px = int(round(work_size * (spec.padding / 100.0)))
            usable = max(16, int(round((work_size - 2 * pad_px) * spec.scale)))
            fitted = fit_image_in_box(symbol, usable, padding_px=0)
            cx = (work_size - usable) // 2 + int(round(work_size * (spec.offset_x / 100.0)))
            cy = (work_size - usable) // 2 + int(round(work_size * (spec.offset_y / 100.0)))
            canvas.alpha_composite(fitted, (cx, cy))
    else:
        canvas = _draw_fluent_folder_base(work_size, spec.color_hex, spec.folder_style)
        if spec.mode == IconMode.BADGE:
            flap_center_x = work_size // 2
            flap_center_y = int(round(work_size * 0.585))
            flap_width = int(round(work_size * 0.84))
            flap_height = int(round(work_size * 0.55))

            pad_px = int(round(min(flap_width, flap_height) * (spec.padding / 100.0)))
            max_box = max(16, min(flap_width, flap_height) - pad_px * 2)
            badge_size = max(16, int(round(max_box * spec.scale)))

            symbol = _resolve_symbol_image(spec, badge_size, lib, folder_rgb)
            if symbol is not None:
                fitted = fit_image_in_box(symbol, badge_size, padding_px=0)
                fitted = _add_subtle_symbol_shadow(fitted, blur_px=work_size * 0.008)
                x = flap_center_x - badge_size // 2 + int(round(work_size * (spec.offset_x / 100.0)))
                y = flap_center_y - badge_size // 2 + int(round(work_size * (spec.offset_y / 100.0)))
                canvas.alpha_composite(fitted, (x, y))

        text_layer = _render_text_layer(work_size, spec, folder_rgb)
        if text_layer is not None:
            canvas = Image.alpha_composite(canvas, text_layer)

    if work_size != size:
        return canvas.resize((size, size), Image.Resampling.LANCZOS)
    return canvas
