"""Persistent storage path resolution and bundled asset lookup."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def _default_base_dir() -> Path:
    env_override = os.environ.get("PALE_DATA_DIR")
    if env_override:
        return Path(env_override).expanduser().resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "Pale"
    return Path.home() / ".pale"


@dataclass(frozen=True)
class AppPaths:
    """Resolved directories and files used by Pale for persistent storage."""

    base_dir: Path
    icons_dir: Path
    backups_dir: Path
    logs_dir: Path
    db_path: Path
    settings_path: Path

    @classmethod
    def resolve(cls, base_dir: Path | None = None) -> "AppPaths":
        """Build an ``AppPaths`` instance rooted at ``base_dir`` or the default AppData dir."""
        root = Path(base_dir).expanduser().resolve() if base_dir is not None else _default_base_dir()
        return cls(
            base_dir=root,
            icons_dir=root / "icons",
            backups_dir=root / "backups",
            logs_dir=root / "logs",
            db_path=root / "pale.db",
            settings_path=root / "settings.json",
        )

    def ensure_dirs(self) -> None:
        """Create all persistent application directories if they do not exist."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.icons_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)


def resource_path(relative: str) -> Path:
    """Return the absolute path to a bundled resource in dev or PyInstaller mode."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        for candidate in (Path(meipass) / "pale" / relative, Path(meipass) / relative):
            if candidate.exists():
                return candidate
    package_root = Path(__file__).resolve().parent.parent
    return package_root / relative
