"""Tests for icon rendering, SVG/PNG/JPG/ICO loading, and multi-size ICO creation."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from pale.core.models import FOLDER_STYLES, CustomizationSpec, IconMode, TintMode
from pale.icons.folder_renderer import render_folder_image
from pale.icons.ico_writer import WINDOWS_ICO_SIZES, generate_cached_ico, save_multi_size_ico
from pale.icons.image_loader import load_image_rgba
from pale.icons.library import IconLibrary


def test_builtin_library_loads_all_24_icons() -> None:
    lib = IconLibrary()
    entries = lib.all()
    assert len(entries) == 24
    assert lib.get("star") is not None
    assert len(lib.search("code")) >= 1
    assert "Media" in lib.categories()


def test_render_color_only_preserves_transparency(qt_app) -> None:
    spec = CustomizationSpec(color_hex="#A7C4F2", mode=IconMode.COLOR_ONLY)
    img = render_folder_image(spec, size=256)
    assert img.mode == "RGBA"
    assert img.size == (256, 256)
    # Corners outside folder silhouette must stay transparent
    assert img.getpixel((0, 0))[3] == 0
    # Center of folder flap must be opaque
    assert img.getpixel((128, 150))[3] == 255


def test_render_badge_with_builtin_svg_and_generate_ico(qt_app, app_paths) -> None:
    spec = CustomizationSpec(
        color_hex="#2D78DC",
        mode=IconMode.BADGE,
        builtin_icon_id="rocket",
        scale=0.55,
        offset_x=2,
        offset_y=4,
        padding=4,
        tint_mode=TintMode.AUTO,
    )
    ico_path = generate_cached_ico(spec, app_paths.icons_dir)
    assert ico_path.exists()
    assert ico_path.stat().st_size > 1000

    with Image.open(ico_path) as ico:
        sizes = ico.info.get("sizes")
        assert sizes is not None
        for expected in WINDOWS_ICO_SIZES:
            assert expected in sizes


def test_render_replace_with_custom_png_jpg_and_ico(qt_app, tmp_path: Path) -> None:
    # Create a custom PNG with transparency
    png_path = tmp_path / "badge.png"
    png = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(png)
    draw.ellipse([16, 16, 112, 112], fill=(220, 40, 80, 255))
    png.save(png_path)

    spec_png = CustomizationSpec(
        mode=IconMode.REPLACE,
        icon_source=str(png_path),
        scale=0.8,
        padding=5,
        tint_mode=TintMode.ORIGINAL,
    )
    rendered = render_folder_image(spec_png, size=128)
    assert rendered.size == (128, 128)
    assert rendered.getpixel((2, 2))[3] == 0
    center = rendered.getpixel((64, 64))
    assert center[3] == 255
    assert center[0] > 180

    # Create a custom JPG
    jpg_path = tmp_path / "photo.jpg"
    Image.new("RGB", (96, 64), (30, 140, 90)).save(jpg_path)
    loaded_jpg = load_image_rgba(jpg_path)
    assert loaded_jpg.mode == "RGBA"
    assert loaded_jpg.size == (96, 64)

    # Create a multi-size ICO and ensure load_image_rgba selects the largest frame
    ico_path = tmp_path / "multi.ico"
    save_multi_size_ico(png, ico_path)
    loaded_ico = load_image_rgba(ico_path)
    assert loaded_ico.mode == "RGBA"
    assert loaded_ico.size == (256, 256)


def test_render_all_folder_styles_and_text_overlay(qt_app, app_paths) -> None:
    rendered_styles = []
    for style in FOLDER_STYLES:
        spec = CustomizationSpec(
            color_hex="#F2B840",
            folder_style=style,
            text_content="Work",
            text_font="Arial",
            text_size=18,
            text_bold=True,
        )
        img = render_folder_image(spec, size=256)
        assert img.mode == "RGBA"
        assert img.size == (256, 256)
        rendered_styles.append(img.tobytes())

    # Each folder style must produce a distinct visual silhouette
    assert len(set(rendered_styles)) == len(FOLDER_STYLES)

    ico_path = generate_cached_ico(
        CustomizationSpec(color_hex="#F2B840", folder_style="tilted", text_content="2026"),
        app_paths.icons_dir,
    )
    assert ico_path.exists()
    assert ico_path.stat().st_size > 1000
