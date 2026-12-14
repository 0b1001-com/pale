"""Inspect a folder's current customized icon from ``desktop.ini``."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pale.windows.desktop_ini import read_desktop_ini


@dataclass(frozen=True)
class CurrentFolderIconInfo:
    """Resolved icon information for a folder."""

    has_custom_icon: bool
    raw_value: str | None
    icon_path: Path | None
    icon_index: int = 0


def _split_icon_resource(raw: str) -> tuple[str, int]:
    text = raw.strip().strip('"')
    if "," in text:
        path_part, idx_part = text.rsplit(",", 1)
        try:
            return path_part.strip().strip('"'), int(idx_part.strip())
        except ValueError:
            return text, 0
    return text, 0


def _resolve_icon_path(folder_path: Path, raw_path: str) -> Path | None:
    expanded = os.path.expandvars(raw_path).strip().strip('"')
    if not expanded:
        return None
    candidate = Path(expanded)
    if not candidate.is_absolute():
        candidate = (folder_path / candidate).resolve()
    if candidate.exists() and candidate.is_file():
        return candidate
    return None


def inspect_folder_icon(folder_path: Path) -> CurrentFolderIconInfo:
    """Read ``desktop.ini`` and resolve the folder's currently assigned icon path."""
    if not folder_path.exists() or not folder_path.is_dir():
        return CurrentFolderIconInfo(False, None, None, 0)

    state = read_desktop_ini(folder_path)
    if not state.exists:
        return CurrentFolderIconInfo(False, None, None, 0)

    if state.icon_resource:
        raw_path, index = _split_icon_resource(state.icon_resource)
        resolved = _resolve_icon_path(folder_path, raw_path)
        return CurrentFolderIconInfo(True, state.icon_resource, resolved, index)

    if state.icon_file:
        index = 0
        if state.icon_index:
            try:
                index = int(state.icon_index)
            except ValueError:
                index = 0
        resolved = _resolve_icon_path(folder_path, state.icon_file)
        return CurrentFolderIconInfo(True, state.icon_file, resolved, index)

    return CurrentFolderIconInfo(False, None, None, 0)
