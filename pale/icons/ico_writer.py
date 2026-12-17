"""Multi-resolution Windows ``.ico`` generation and persistent icon caching."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from pale.core.models import CustomizationSpec
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary

WINDOWS_ICO_SIZES: list[tuple[int, int]] = [
    (256, 256),
    (128, 128),
    (64, 64),
    (48, 48),
    (32, 32),
    (16, 16),
]


def save_multi_size_ico(master_image: Image.Image, output_path: Path) -> Path:
    """Save ``master_image`` as a multi-resolution Windows ``.ico`` atomically."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rgba = master_image.convert("RGBA")
    if rgba.size != (256, 256):
        base_256 = rgba.resize((256, 256), Image.Resampling.LANCZOS)
    else:
        base_256 = rgba

    tmp_path = output_path.with_suffix(".ico.tmp")
    base_256.save(
        tmp_path,
        format="ICO",
        sizes=WINDOWS_ICO_SIZES,
        bitmap_format="bmp",
    )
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
    key = spec.content_key(extra_salt=unique_salt)
    target_path = icons_dir / f"pale_{key}.ico"
    if target_path.exists() and target_path.stat().st_size > 0:
        return target_path

    master = render_folder_image(spec, size=512, library=library)
    return save_multi_size_ico(master, target_path)
