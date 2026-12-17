"""Bundled royalty-free (SIL OFL) Google Fonts registration for Pale."""

from __future__ import annotations

import logging

from PySide6.QtGui import QFontDatabase

from pale.config.paths import resource_path

logger = logging.getLogger(__name__)

_LOADED_FAMILIES: list[str] | None = None
_PREFERRED_ORDER = [
    "Archivo",
    "Roboto",
    "Montserrat",
    "Poppins",
    "Oswald",
    "Playfair Display",
    "Lora",
    "Space Mono",
]


def load_bundled_fonts() -> list[str]:
    """Register all bundled ``.ttf``/``.otf`` fonts once and return ordered family names."""
    global _LOADED_FAMILIES
    if _LOADED_FAMILIES is not None:
        return list(_LOADED_FAMILIES)

    fonts_dir = resource_path("assets/fonts")
    families: set[str] = set()
    if fonts_dir.exists():
        for font_file in sorted(fonts_dir.iterdir()):
            if font_file.suffix.lower() not in (".ttf", ".otf"):
                continue
            font_id = QFontDatabase.addApplicationFont(str(font_file))
            if font_id < 0:
                logger.warning("Could not load bundled font: %s", font_file)
                continue
            for fam in QFontDatabase.applicationFontFamilies(font_id):
                families.add(fam)

    ordered = [f for f in _PREFERRED_ORDER if f in families]
    for fam in sorted(families):
        if fam not in ordered:
            ordered.append(fam)
    if "Impact" not in ordered and "Impact" in QFontDatabase.families():
        ordered.append("Impact")

    _LOADED_FAMILIES = ordered or ["Archivo", "Arial"]
    return list(_LOADED_FAMILIES)
