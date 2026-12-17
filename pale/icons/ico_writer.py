"""Spec-compliant multi-resolution Windows ``.ico`` writer and persistent cache."""

from __future__ import annotations

import io
import struct
from pathlib import Path

from PIL import Image

from pale.core.models import CustomizationSpec
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary

# Full Windows 10/11 Explorer & HiDPI scaling sizes (100%, 125%, 150%, 200%, Large Icons 96px)
WINDOWS_ICO_SIZES: list[tuple[int, int]] = [
    (16, 16),
    (20, 20),
    (24, 24),
    (32, 32),
    (40, 40),
    (48, 48),
    (64, 64),
    (96, 96),
    (128, 128),
    (256, 256),
]

ICO_FORMAT_VERSION = "v2"


def _encode_png_frame(frame: Image.Image) -> bytes:
    buf = io.BytesIO()
    frame.save(buf, format="PNG")
    return buf.getvalue()


def _encode_bmp_frame(frame: Image.Image) -> bytes:
    """Encode a 32-bit BGRA DIB + 4-byte-aligned 1-bit AND mask for Windows Explorer."""
    w, h = frame.size
    flipped = frame.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    r, g, b, a = flipped.split()
    bgra_bytes = Image.merge("RGBA", (b, g, r, a)).tobytes()

    # Build bottom-up 1-bit AND mask (1 = transparent pixel where alpha == 0, 0 = opaque)
    alpha_bytes = a.tobytes()
    row_stride = ((w + 31) // 32) * 4
    and_mask = bytearray(row_stride * h)
    for y in range(h):
        src_row = y * w
        dst_row = y * row_stride
        for x in range(w):
            if alpha_bytes[src_row + x] == 0:
                and_mask[dst_row + (x >> 3)] |= 0x80 >> (x & 7)

    bih = struct.pack(
        "<IiiHHIIiiII",
        40,  # biSize
        w,  # biWidth
        h * 2,  # biHeight (XOR + AND)
        1,  # biPlanes
        32,  # biBitCount
        0,  # biCompression (BI_RGB)
        len(bgra_bytes) + len(and_mask),  # biSizeImage
        0,
        0,
        0,
        0,
    )
    return bih + bgra_bytes + bytes(and_mask)


def save_multi_size_ico(master_image: Image.Image, output_path: Path) -> Path:
    """Save ``master_image`` as a crisp, spec-compliant Windows ``.ico`` atomically."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rgba = master_image.convert("RGBA")

    encoded_frames: list[tuple[int, int, bytes]] = []
    for w, h in WINDOWS_ICO_SIZES:
        frame = rgba if rgba.size == (w, h) else rgba.resize((w, h), Image.Resampling.LANCZOS)
        payload = _encode_png_frame(frame) if w >= 256 or h >= 256 else _encode_bmp_frame(frame)
        encoded_frames.append((w, h, payload))

    out = bytearray()
    out.extend(struct.pack("<HHH", 0, 1, len(encoded_frames)))

    offset = 6 + len(encoded_frames) * 16
    for w, h, payload in encoded_frames:
        out.extend(
            struct.pack(
                "<BBBBHHII",
                w if w < 256 else 0,
                h if h < 256 else 0,
                0,
                0,
                1,
                32,
                len(payload),
                offset,
            )
        )
        offset += len(payload)

    for _w, _h, payload in encoded_frames:
        out.extend(payload)

    tmp_path = output_path.with_suffix(".ico.tmp")
    tmp_path.write_bytes(bytes(out))
    tmp_path.replace(output_path)
    return output_path


def generate_cached_ico(
    spec: CustomizationSpec,
    icons_dir: Path,
    library: IconLibrary | None = None,
    unique_salt: str | None = None,
) -> Path:
    """Generate (or reuse) a content-hashed persistent ``.ico`` file in ``icons_dir``.

    Using a content hash in the filename ensures Windows Explorer sees a fresh
    icon file path whenever a folder's customization changes, bypassing the
    shell's path-keyed icon cache.
    """
    icons_dir.mkdir(parents=True, exist_ok=True)
    salt = f"{ICO_FORMAT_VERSION}:{unique_salt}" if unique_salt else ICO_FORMAT_VERSION
    key = spec.content_key(extra_salt=salt)
    target_path = icons_dir / f"pale_{key}.ico"
    if target_path.exists() and target_path.stat().st_size > 0:
        return target_path

    master = render_folder_image(spec, size=1024, library=library, fast_preview=False)
    return save_multi_size_ico(master, target_path)
