"""Windows Shell folder custom settings, PIDL notifications, and DWM dark titlebar."""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"

SHCNE_ATTRIBUTES = 0x00000800
SHCNE_UPDATEDIR = 0x00001000
SHCNE_UPDATEITEM = 0x00002000
SHCNE_ASSOCCHANGED = 0x08000000

SHCNF_IDLIST = 0x0000
SHCNF_PATHW = 0x0005
SHCNF_FLUSH = 0x1000
SHCNF_FLUSHNOWAIT = 0x2000

FCSM_ICONFILE = 0x00000010
FCS_FORCEWRITE = 0x00000002

DWMWA_USE_IMMUTABLE_DARK_MODE = 20
DWMWA_USE_IMMUTABLE_DARK_MODE_FALLBACK = 19

if IS_WINDOWS:
    from ctypes import wintypes

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class _SHFOLDERCUSTOMSETTINGS(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("dwMask", wintypes.DWORD),
            ("pvid", ctypes.POINTER(_GUID)),
            ("pszWebViewTemplate", wintypes.LPWSTR),
            ("cchWebViewTemplate", wintypes.DWORD),
            ("pszWebViewTemplateVersion", wintypes.LPWSTR),
            ("pszInfoTip", wintypes.LPWSTR),
            ("cchInfoTip", wintypes.DWORD),
            ("pclsid", ctypes.POINTER(_GUID)),
            ("dwFlags", wintypes.DWORD),
            ("pszIconFile", wintypes.LPWSTR),
            ("cchIconFile", wintypes.DWORD),
            ("iIconIndex", ctypes.c_int),
            ("pszLogo", wintypes.LPWSTR),
            ("cchLogo", wintypes.DWORD),
        ]

    _shell32 = ctypes.WinDLL("shell32", use_last_error=False)
    _SHChangeNotify = _shell32.SHChangeNotify
    _SHChangeNotify.argtypes = [
        ctypes.c_long,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    _SHChangeNotify.restype = None

    _ILCreateFromPathW = _shell32.ILCreateFromPathW
    _ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    _ILCreateFromPathW.restype = ctypes.c_void_p

    _ILFree = _shell32.ILFree
    _ILFree.argtypes = [ctypes.c_void_p]
    _ILFree.restype = None

    _SHGetSetFolderCustomSettings = _shell32.SHGetSetFolderCustomSettings
    _SHGetSetFolderCustomSettings.argtypes = [
        ctypes.POINTER(_SHFOLDERCUSTOMSETTINGS),
        wintypes.LPCWSTR,
        wintypes.DWORD,
    ]
    _SHGetSetFolderCustomSettings.restype = ctypes.c_long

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
    _ILCreateFromPathW = None
    _ILFree = None
    _SHGetSetFolderCustomSettings = None
    _DwmSetWindowAttribute = None


def apply_shell_folder_icon(folder_path: Path, ico_path: Path, icon_index: int = 0) -> bool:
    """Register a folder's custom icon via Windows Shell ``SHGetSetFolderCustomSettings``."""
    if not IS_WINDOWS or _SHGetSetFolderCustomSettings is None:
        return False
    try:
        resolved_folder = str(folder_path.resolve())
        resolved_ico = str(ico_path.resolve())
        fcs = _SHFOLDERCUSTOMSETTINGS()
        fcs.dwSize = ctypes.sizeof(_SHFOLDERCUSTOMSETTINGS)
        fcs.dwMask = FCSM_ICONFILE
        fcs.pszIconFile = resolved_ico
        fcs.cchIconFile = 0
        fcs.iIconIndex = int(icon_index)
        hr = _SHGetSetFolderCustomSettings(ctypes.byref(fcs), resolved_folder, FCS_FORCEWRITE)
        return hr == 0
    except Exception as exc:
        logger.debug("SHGetSetFolderCustomSettings apply failed for %s: %s", folder_path, exc)
        return False


def clear_shell_folder_icon(folder_path: Path) -> bool:
    """Evict a folder's custom icon from Windows Shell via ``SHGetSetFolderCustomSettings``."""
    if not IS_WINDOWS or _SHGetSetFolderCustomSettings is None:
        return False
    try:
        resolved_folder = str(folder_path.resolve())
        fcs = _SHFOLDERCUSTOMSETTINGS()
        fcs.dwSize = ctypes.sizeof(_SHFOLDERCUSTOMSETTINGS)
        fcs.dwMask = FCSM_ICONFILE
        fcs.pszIconFile = None
        fcs.cchIconFile = 0
        fcs.iIconIndex = 0
        hr = _SHGetSetFolderCustomSettings(ctypes.byref(fcs), resolved_folder, FCS_FORCEWRITE)
        return hr == 0
    except Exception as exc:
        logger.debug("SHGetSetFolderCustomSettings clear failed for %s: %s", folder_path, exc)
        return False


def notify_folder_updated(folder_path: Path) -> None:
    """Ask Windows Explorer to refresh the icon of ``folder_path`` immediately."""
    if not IS_WINDOWS or _SHChangeNotify is None:
        return
    try:
        resolved = str(folder_path.resolve())
        pidl_folder = _ILCreateFromPathW(resolved) if _ILCreateFromPathW is not None else None
        if pidl_folder:
            try:
                _SHChangeNotify(SHCNE_ATTRIBUTES, SHCNF_IDLIST | SHCNF_FLUSH, pidl_folder, None)
                _SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_IDLIST | SHCNF_FLUSH, pidl_folder, None)
            finally:
                if _ILFree is not None:
                    _ILFree(pidl_folder)
        else:
            folder_buf = ctypes.create_unicode_buffer(resolved)
            _SHChangeNotify(
                SHCNE_ATTRIBUTES,
                SHCNF_PATHW | SHCNF_FLUSH,
                ctypes.cast(folder_buf, ctypes.c_void_p),
                None,
            )
            _SHChangeNotify(
                SHCNE_UPDATEITEM,
                SHCNF_PATHW | SHCNF_FLUSH,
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
            parent_str = str(parent.resolve())
            pidl_parent = _ILCreateFromPathW(parent_str) if _ILCreateFromPathW is not None else None
            if pidl_parent:
                try:
                    _SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_IDLIST | SHCNF_FLUSH, pidl_parent, None)
                finally:
                    if _ILFree is not None:
                        _ILFree(pidl_parent)
            else:
                parent_buf = ctypes.create_unicode_buffer(parent_str)
                _SHChangeNotify(
                    SHCNE_UPDATEDIR,
                    SHCNF_PATHW | SHCNF_FLUSH,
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
