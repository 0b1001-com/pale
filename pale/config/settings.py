"""JSON-backed user settings persistence."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

CUSTOM_COLOR_SLOTS = 16


@dataclass
class AppSettings:
    """Persistent user interface and application preferences."""

    theme: str = "light"
    sidebar_collapsed: bool = False
    last_browse_dir: str = ""
    default_tint_mode: str = "auto"
    recent_limit: int = 25
    custom_colors: list[str] = field(default_factory=lambda: [""] * CUSTOM_COLOR_SLOTS)

    def __post_init__(self) -> None:
        normalized = [str(c) if c else "" for c in list(self.custom_colors or [])[:CUSTOM_COLOR_SLOTS]]
        while len(normalized) < CUSTOM_COLOR_SLOTS:
            normalized.append("")
        self.custom_colors = normalized

    @classmethod
    def load(cls, path: Path) -> "AppSettings":
        """Load settings from JSON, falling back to defaults on missing or invalid files."""
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load settings from %s: %s", path, exc)
            return cls()

        theme = raw.get("theme", "light")
        if theme not in ("light", "dark"):
            theme = "light"

        tint_mode = raw.get("default_tint_mode", "auto")
        if tint_mode not in ("auto", "original", "custom"):
            tint_mode = "auto"

        recent_limit = raw.get("recent_limit", 25)
        if not isinstance(recent_limit, int) or recent_limit < 1:
            recent_limit = 25

        raw_custom = raw.get("custom_colors", [])
        if not isinstance(raw_custom, list):
            raw_custom = []

        return cls(
            theme=theme,
            sidebar_collapsed=bool(raw.get("sidebar_collapsed", False)),
            last_browse_dir=str(raw.get("last_browse_dir", "")),
            default_tint_mode=tint_mode,
            recent_limit=recent_limit,
            custom_colors=[str(c) if c else "" for c in raw_custom],
        )

    def save(self, path: Path) -> None:
        """Persist settings atomically to ``path``."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp_path.replace(path)
