"""Curated Fluent-inspired color palettes for folder customization."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_FOLDER_COLOR = "#F2B840"


@dataclass(frozen=True)
class ColorSwatch:
    """A named color swatch shown in the palette grid."""

    name: str
    hex_code: str


PALETTES: dict[str, list[ColorSwatch]] = {
    "Pastel": [
        ColorSwatch("Buttercream", "#F6D785"),
        ColorSwatch("Peach", "#F5B895"),
        ColorSwatch("Blush Rose", "#F2A7B5"),
        ColorSwatch("Lavender", "#C7B2F0"),
        ColorSwatch("Periwinkle", "#A7C4F2"),
        ColorSwatch("Sky Mist", "#97D7EC"),
        ColorSwatch("Mint", "#9CE0C2"),
        ColorSwatch("Sage", "#B8DAA6"),
        ColorSwatch("Apricot", "#F6C48E"),
        ColorSwatch("Lilac", "#DFB5EA"),
        ColorSwatch("Seafoam", "#9DDED3"),
        ColorSwatch("Warm Sand", "#E5D2B5"),
    ],
    "Muted": [
        ColorSwatch("Ochre", "#D19E4B"),
        ColorSwatch("Terracotta", "#C5795C"),
        ColorSwatch("Dusty Rose", "#BA7985"),
        ColorSwatch("Plum", "#8E739F"),
        ColorSwatch("Slate Blue", "#6786AB"),
        ColorSwatch("Teal", "#57969E"),
        ColorSwatch("Eucalyptus", "#6FA085"),
        ColorSwatch("Olive", "#959F61"),
        ColorSwatch("Camel", "#B99A74"),
        ColorSwatch("Mauve", "#A68295"),
        ColorSwatch("Denim", "#566F8E"),
        ColorSwatch("Moss", "#788B6E"),
    ],
    "Vibrant": [
        ColorSwatch("Fluent Gold", "#F2B840"),
        ColorSwatch("Tangerine", "#EB7A2D"),
        ColorSwatch("Coral Red", "#DC4D57"),
        ColorSwatch("Magenta", "#C64B98"),
        ColorSwatch("Violet", "#855CE0"),
        ColorSwatch("Cobalt", "#2D78DC"),
        ColorSwatch("Cerulean", "#1DA2D8"),
        ColorSwatch("Emerald", "#26A673"),
        ColorSwatch("Lime", "#7BB835"),
        ColorSwatch("Crimson", "#C7323F"),
        ColorSwatch("Indigo", "#4C5FD5"),
        ColorSwatch("Turquoise", "#17A89E"),
    ],
    "Monochromatic": [
        ColorSwatch("Porcelain", "#F0F2F5"),
        ColorSwatch("Silver", "#D6DBE1"),
        ColorSwatch("Fog", "#B8C0CA"),
        ColorSwatch("Pewter", "#96A0AD"),
        ColorSwatch("Steel", "#76818F"),
        ColorSwatch("Graphite", "#5A6370"),
        ColorSwatch("Charcoal", "#404752"),
        ColorSwatch("Obsidian", "#292E36"),
        ColorSwatch("Warm Ivory", "#EAE4DA"),
        ColorSwatch("Stone", "#B7AFA3"),
        ColorSwatch("Taupe", "#8A8176"),
        ColorSwatch("Espresso", "#4D463F"),
    ],
}

PALETTE_NAMES: list[str] = list(PALETTES.keys())


def normalize_hex(value: str) -> str:
    """Validate and normalize a HEX color string to uppercase ``#RRGGBB``."""
    cleaned = value.strip()
    if cleaned.startswith("#"):
        cleaned = cleaned[1:]
    if len(cleaned) == 3 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6 or not all(c in "0123456789abcdefABCDEF" for c in cleaned):
        raise ValueError(f"Invalid HEX color: {value!r}")
    return f"#{cleaned.upper()}"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert ``#RRGGBB`` into an ``(r, g, b)`` tuple."""
    norm = normalize_hex(hex_color)
    return int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Convert 0-255 RGB integers to ``#RRGGBB``."""
    rc = max(0, min(255, int(r)))
    gc = max(0, min(255, int(g)))
    bc = max(0, min(255, int(b)))
    return f"#{rc:02X}{gc:02X}{bc:02X}"
