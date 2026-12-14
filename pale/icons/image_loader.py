"""Unified image loader for PNG, JPG, SVG, and ICO files."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

from pale.icons.svg_loader import render_svg_to_rgba

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".ico"}


def load_image_rgba(path: Path, target_size: int = 512) -> Image.Image:
    """Load a supported image file as an ``RGBA`` Pillow Image.

    For ``.ico`` files, selects the highest-resolution frame stored inside the icon
    so upscaling artifacts are avoided.
    """
    ext = path.suffix.lower()
    if ext not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(f"Unsupported image format: {ext or '(none)'}")
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")

    if ext == ".svg":
        return render_svg_to_rgba(path, size=target_size)

    with Image.open(path) as img:
        if ext == ".ico":
            sizes = img.info.get("sizes")
            if sizes:
                best_size = max(sizes, key=lambda s: s[0] * s[1])
                try:
                    img.size = best_size
                except Exception:
                    pass
            return img.convert("RGBA")

        exif_fixed = ImageOps.exif_transpose(img)
        return exif_fixed.convert("RGBA")


def fit_image_in_box(
    image: Image.Image,
    box_size: int,
    padding_px: int = 0,
) -> Image.Image:
    """Resize ``image`` preserving aspect ratio to fit inside ``box_size`` with padding."""
    inner = max(1, box_size - (padding_px * 2))
    src = image.convert("RGBA")
    src_w, src_h = src.size
    if src_w <= 0 or src_h <= 0:
        return Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))

    scale = min(inner / src_w, inner / src_h)
    new_w = max(1, int(round(src_w * scale)))
    new_h = max(1, int(round(src_h * scale)))
    resized = src.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    offset = ((box_size - new_w) // 2, (box_size - new_h) // 2)
    canvas.paste(resized, offset, resized)
    return canvas
