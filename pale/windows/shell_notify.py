"""Windows Shell folder custom settings, PIDL & Quick Access notifications, and DWM dark titlebar."""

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
SHCNE_UPDATEIMAGE = 0x00008000
SHCNE_ASSOCCHANGED = 0x08000000

SHCNF_IDLIST = 0x0000
SHCNF_DWORD = 0x0003
SHCNF_PATHW = 0x0005
SHCNF_FLUSH = 0x1000
SHCNF_FLUSHNOWAIT = 0x2000

FCSM_ICONFILE = 0x00000010
FCS_FORCEWRITE = 0x00000002

SHGFI_SYSICONINDEX = 0x000004000
SHGFI_SMALLICON = 0x000000001
SHGFI_USEFILEATTRIBUTES = 0x000000010
FILE_ATTRIBUTE_DIRECTORY = 0x00000010

QUICK_ACCESS_SHELL_PATH = "shell:::{679f85cb-0220-4080-b29b-5540cc05aab6}"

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

    class _SHFILEINFOW(ctypes.Structure):
        _fields_ = [
            ("hIcon", wintypes.HICON),
            ("iIcon", ctypes.c_int),
            ("dwAttributes", wintypes.DWORD),
            ("szDisplayName", wintypes.WCHAR * 260),
            ("szTypeName", wintypes.WCHAR * 80),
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

    _SHParseDisplayName = _shell32.SHParseDisplayName
    _SHParseDisplayName.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    _SHParseDisplayName.restype = ctypes.c_long

    _SHGetFileInfoW = _shell32.SHGetFileInfoW
    _SHGetFileInfoW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.POINTER(_SHFILEINFOW),
        wintypes.UINT,
        wintypes.UINT,
    ]
    _SHGetFileInfoW.restype = ctypes.c_size_t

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
    _SHParseDisplayName = None
    _SHGetFileInfoW = None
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


def _refresh_quick_access_and_image_list(resolved_folder: str) -> None:
    """Invalidate the folder's small system image-list entry and nudge Quick Access."""
    if _SHGetFileInfoW is not None and _SHChangeNotify is not None:
        try:
            sfi = _SHFILEINFOW()
            ok = _SHGetFileInfoW(
                resolved_folder,
                FILE_ATTRIBUTE_DIRECTORY,
                ctypes.byref(sfi),
                ctypes.sizeof(sfi),
                SHGFI_SYSICONINDEX | SHGFI_SMALLICON,
            )
            if ok and sfi.iIcon >= 0:
                _SHChangeNotify(
                    SHCNE_UPDATEIMAGE,
                    SHCNF_DWORD | SHCNF_FLUSHNOWAIT,
                    ctypes.c_void_p(sfi.iIcon),
                    None,
                )
        except Exception:
            pass

    if _SHParseDisplayName is not None and _SHChangeNotify is not None:
        try:
            qa_pidl = ctypes.c_void_p()
            hr = _SHParseDisplayName(
                QUICK_ACCESS_SHELL_PATH,
                None,
                ctypes.byref(qa_pidl),
                0,
                None,
            )
            if hr == 0 and qa_pidl.value:
                try:
                    _SHChangeNotify(
                        SHCNE_UPDATEDIR,
                        SHCNF_IDLIST | SHCNF_FLUSHNOWAIT,
                        qa_pidl.value,
                        None,
                    )
                finally:
                    if _ILFree is not None:
                        _ILFree(qa_pidl.value)
        except Exception:
            pass


def notify_folder_updated(folder_path: Path) -> None:
    """Ask Windows Explorer and Quick Access to refresh ``folder_path`` immediately."""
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

        _refresh_quick_access_and_image_list(resolved)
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
