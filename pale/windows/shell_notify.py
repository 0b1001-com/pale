"""Windows Shell change notifications and DWM dark titlebar helpers."""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"

SHCNE_ATTRIBUTES = 0x00000800
SHCNE_UPDATEITEM = 0x00002000
SHCNE_UPDATEDIR = 0x00001000
SHCNE_ASSOCCHANGED = 0x08000000

SHCNF_PATHW = 0x0005
SHCNF_IDLIST = 0x0000
SHCNF_FLUSHNOWAIT = 0x2000

DWMWA_USE_IMMUTABLE_DARK_MODE = 20
DWMWA_USE_IMMUTABLE_DARK_MODE_FALLBACK = 19

if IS_WINDOWS:
    from ctypes import wintypes

    _shell32 = ctypes.WinDLL("shell32", use_last_error=False)
    _SHChangeNotify = _shell32.SHChangeNotify
    _SHChangeNotify.argtypes = [
        ctypes.c_long,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    _SHChangeNotify.restype = None

    try:
        _dwmapi = ctypes.WinDLL("dwmapi", use_last_error=False)
        _DwmSetWindowAttribute = _dwmapi.DwmSetWindowAttribute
        _DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        _DwmSetWindowAttribute.restype = ctypes.c_long
    except OSError:
        _DwmSetWindowAttribute = None
else:
    _SHChangeNotify = None
    _DwmSetWindowAttribute = None


def notify_folder_updated(folder_path: Path) -> None:
    """Ask Windows Explorer to refresh the appearance of ``folder_path``."""
    if not IS_WINDOWS or _SHChangeNotify is None:
        return
    try:
        resolved = str(folder_path.resolve())
        folder_buf = ctypes.create_unicode_buffer(resolved)
        _SHChangeNotify(
            SHCNE_ATTRIBUTES,
            SHCNF_PATHW | SHCNF_FLUSHNOWAIT,
            ctypes.cast(folder_buf, ctypes.c_void_p),
            None,
        )
        _SHChangeNotify(
            SHCNE_UPDATEITEM,
            SHCNF_PATHW | SHCNF_FLUSHNOWAIT,
            ctypes.cast(folder_buf, ctypes.c_void_p),
            None,
        )
        ini_path = folder_path / "desktop.ini"
        if ini_path.exists():
            ini_buf = ctypes.create_unicode_buffer(str(ini_path.resolve()))
            _SHChangeNotify(
                SHCNE_UPDATEITEM,
                SHCNF_PATHW | SHCNF_FLUSHNOWAIT,
                ctypes.cast(ini_buf, ctypes.c_void_p),
                None,
            )
        parent = folder_path.parent
        if parent.exists():
            parent_buf = ctypes.create_unicode_buffer(str(parent.resolve()))
            _SHChangeNotify(
                SHCNE_UPDATEDIR,
                SHCNF_PATHW | SHCNF_FLUSHNOWAIT,
                ctypes.cast(parent_buf, ctypes.c_void_p),
                None,
            )
    except Exception as exc:
        logger.debug("SHChangeNotify failed for %s: %s", folder_path, exc)


def notify_shell_global_refresh() -> None:
    """Send ``SHCNE_ASSOCCHANGED`` to nudge Explorer to re-read icon associations."""
    if not IS_WINDOWS or _SHChangeNotify is None:
        return
    try:
        _SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST | SHCNF_FLUSHNOWAIT, None, None)
    except Exception as exc:
        logger.debug("Global SHChangeNotify failed: %s", exc)


def set_dark_titlebar(hwnd: int, dark: bool) -> bool:
    """Toggle Windows 11 native dark titlebar on a window handle."""
    if not IS_WINDOWS or _DwmSetWindowAttribute is None or not hwnd:
        return False
    value = ctypes.c_int(1 if dark else 0)
    for attr in (DWMWA_USE_IMMUTABLE_DARK_MODE, DWMWA_USE_IMMUTABLE_DARK_MODE_FALLBACK):
        try:
            hr = _DwmSetWindowAttribute(
                hwnd,
                attr,
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if hr == 0:
                return True
        except Exception:
            continue
    return False
