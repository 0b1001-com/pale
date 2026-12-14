"""Win32 file and folder attribute helpers via ``ctypes.windll.kernel32``."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

FILE_ATTRIBUTE_READONLY = 0x00000001
FILE_ATTRIBUTE_HIDDEN = 0x00000002
FILE_ATTRIBUTE_SYSTEM = 0x00000004
FILE_ATTRIBUTE_DIRECTORY = 0x00000010
FILE_ATTRIBUTE_ARCHIVE = 0x00000020
FILE_ATTRIBUTE_NORMAL = 0x00000080
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF

if IS_WINDOWS:
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _GetFileAttributesW = _kernel32.GetFileAttributesW
    _GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
    _GetFileAttributesW.restype = wintypes.DWORD

    _SetFileAttributesW = _kernel32.SetFileAttributesW
    _SetFileAttributesW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
    _SetFileAttributesW.restype = wintypes.BOOL
else:
    _GetFileAttributesW = None
    _SetFileAttributesW = None


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise OSError("Windows file attribute APIs are only available on Windows.")


def get_attributes(path: Path) -> int:
    """Return Win32 attribute bitmask for ``path``."""
    _require_windows()
    attrs = int(_GetFileAttributesW(str(path)))
    if attrs == INVALID_FILE_ATTRIBUTES:
        err = ctypes.get_last_error()
        raise ctypes.WinError(err)
    return attrs


def set_attributes(path: Path, attrs: int) -> None:
    """Set exact Win32 attribute bitmask on ``path``."""
    _require_windows()
    ok = _SetFileAttributesW(str(path), int(attrs))
    if not ok:
        err = ctypes.get_last_error()
        raise ctypes.WinError(err)


def add_attributes(path: Path, mask: int) -> int:
    """Add bitmask flags to ``path`` while preserving existing attributes."""
    current = get_attributes(path)
    updated = current | mask
    if updated != current:
        set_attributes(path, updated)
    return updated


def remove_attributes(path: Path, mask: int) -> int:
    """Clear bitmask flags from ``path`` while preserving other attributes."""
    current = get_attributes(path)
    updated = current & ~mask
    if updated == 0 and not path.is_dir():
        updated = FILE_ATTRIBUTE_NORMAL
    if updated != current:
        set_attributes(path, updated)
    return updated


def make_writable(path: Path) -> None:
    """Strip Read-Only, Hidden, and System flags so ``desktop.ini`` can be edited or deleted."""
    if not IS_WINDOWS or not path.exists():
        return
    remove_attributes(
        path,
        FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM,
    )


def mark_desktop_ini(path: Path) -> None:
    """Mark ``desktop.ini`` as Hidden + System (and clear Read-Only)."""
    if not IS_WINDOWS or not path.exists():
        return
    current = get_attributes(path)
    updated = (current & ~FILE_ATTRIBUTE_READONLY) | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
    set_attributes(path, updated)


def mark_folder_customized(path: Path) -> None:
    """Mark folder Read-Only so Windows Explorer processes its ``desktop.ini``."""
    if not IS_WINDOWS or not path.exists():
        return
    add_attributes(path, FILE_ATTRIBUTE_READONLY)
