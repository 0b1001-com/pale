"""Encoding-aware, line-preserving ``desktop.ini`` reader and updater.

Avoids Python's ``configparser`` so existing comments, key casing, localized
strings with ``%`` characters, and unrelated sections like ``[ViewState]``
or ``[LocalizedFileNames]`` are preserved intact.
"""

from __future__ import annotations

import codecs
from dataclasses import dataclass
from pathlib import Path

from pale.windows.attributes import (
    FILE_ATTRIBUTE_READONLY,
    get_attributes,
    make_writable,
    mark_desktop_ini,
    mark_folder_customized,
    remove_attributes,
    set_attributes,
)

SHELL_SECTION = ".ShellClassInfo"
ICON_KEYS = {"iconresource", "iconfile", "iconindex"}


@dataclass
class DesktopIniState:
    """Parsed snapshot of a folder's ``desktop.ini`` file."""

    exists: bool
    raw_bytes: bytes | None
    encoding: str
    icon_resource: str | None
    icon_file: str | None
    icon_index: str | None


def detect_encoding(raw_bytes: bytes) -> str:
    """Detect text encoding from BOM markers or fall back to UTF-8 / mbcs."""
    if raw_bytes.startswith(codecs.BOM_UTF16_LE):
        return "utf-16"
    if raw_bytes.startswith(codecs.BOM_UTF16_BE):
        return "utf-16-be"
    if raw_bytes.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    try:
        raw_bytes.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "mbcs"


def _desktop_ini_path(folder_path: Path) -> Path:
    return folder_path / "desktop.ini"


def _parse_lines(text: str) -> tuple[str | None, str | None, str | None]:
    current_section: str | None = None
    icon_resource: str | None = None
    icon_file: str | None = None
    icon_index: str | None = None

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(";") or stripped.startswith("#"):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            current_section = stripped[1:-1].strip()
            continue
        if current_section and current_section.lower() == SHELL_SECTION.lower() and "=" in stripped:
            key, value = stripped.split("=", 1)
            key_lower = key.strip().lower()
            val = value.strip()
            if key_lower == "iconresource":
                icon_resource = val
            elif key_lower == "iconfile":
                icon_file = val
            elif key_lower == "iconindex":
                icon_index = val

    return icon_resource, icon_file, icon_index


def read_desktop_ini(folder_path: Path) -> DesktopIniState:
    """Read ``desktop.ini`` from ``folder_path`` if present."""
    ini_path = _desktop_ini_path(folder_path)
    if not ini_path.exists():
        return DesktopIniState(
            exists=False,
            raw_bytes=None,
            encoding="utf-16",
            icon_resource=None,
            icon_file=None,
            icon_index=None,
        )

    raw_bytes = ini_path.read_bytes()
    encoding = detect_encoding(raw_bytes)
    text = raw_bytes.decode(encoding, errors="replace")
    icon_resource, icon_file, icon_index = _parse_lines(text)
    return DesktopIniState(
        exists=True,
        raw_bytes=raw_bytes,
        encoding=encoding,
        icon_resource=icon_resource,
        icon_file=icon_file,
        icon_index=icon_index,
    )


def _split_sections(lines: list[str]) -> list[tuple[str | None, list[str]]]:
    """Group raw lines into ``(section_name, lines_including_header)`` blocks."""
    blocks: list[tuple[str | None, list[str]]] = []
    current_name: str | None = None
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if current_lines or current_name is not None:
                blocks.append((current_name, current_lines))
            current_name = stripped[1:-1].strip()
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines or current_name is not None:
        blocks.append((current_name, current_lines))
    return blocks


def _has_meaningful_content(lines: list[str]) -> bool:
    """Return True if any non-header line contains a key/value or non-empty text."""
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx == 0 and stripped.startswith("[") and stripped.endswith("]"):
            continue
        if stripped:
            return True
    return False


def _write_desktop_ini_bytes(folder_path: Path, text: str) -> None:
    ini_path = _desktop_ini_path(folder_path)
    if ini_path.exists():
        make_writable(ini_path)
    # Windows Explorer natively expects UTF-16 LE with BOM for desktop.ini
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    crlf_text = normalized.replace("\n", "\r\n")
    ini_path.write_bytes(crlf_text.encode("utf-16"))
    mark_desktop_ini(ini_path)
    mark_folder_customized(folder_path)


def set_folder_icon(folder_path: Path, ico_path: Path, icon_index: int = 0) -> Path:
    """Set ``IconResource`` inside ``desktop.ini`` while preserving other configuration."""
    ini_path = _desktop_ini_path(folder_path)
    existing_text = ""
    if ini_path.exists():
        raw = ini_path.read_bytes()
        enc = detect_encoding(raw)
        existing_text = raw.decode(enc, errors="replace")

    lines = existing_text.splitlines() if existing_text else []
    blocks = _split_sections(lines)
    icon_line = f"IconResource={str(ico_path.resolve())},{icon_index}"

    found_shell = False
    new_lines: list[str] = []

    for section_name, sec_lines in blocks:
        if section_name is not None and section_name.lower() == SHELL_SECTION.lower():
            found_shell = True
            header = sec_lines[0]
            body = sec_lines[1:]
            filtered_body: list[str] = []
            inserted = False
            for line in body:
                stripped = line.strip()
                if stripped and not stripped.startswith(";") and not stripped.startswith("#") and "=" in stripped:
                    key = stripped.split("=", 1)[0].strip().lower()
                    if key in ICON_KEYS:
                        if key == "iconresource" and not inserted:
                            filtered_body.append(icon_line)
                            inserted = True
                        continue
                filtered_body.append(line)
            if not inserted:
                filtered_body.insert(0, icon_line)
            new_lines.append(header)
            new_lines.extend(filtered_body)
        else:
            new_lines.extend(sec_lines)

    if not found_shell:
        if new_lines and new_lines[-1].strip():
            new_lines.append("")
        new_lines.append(f"[{SHELL_SECTION}]")
        new_lines.append(icon_line)

    _write_desktop_ini_bytes(folder_path, "\n".join(new_lines))
    return ini_path


def remove_icon_keys(folder_path: Path) -> bool:
    """Remove icon keys from ``desktop.ini``.

    Returns True if ``desktop.ini`` became empty and was deleted; False if preserved.
    """
    ini_path = _desktop_ini_path(folder_path)
    if not ini_path.exists():
        return True

    raw = ini_path.read_bytes()
    enc = detect_encoding(raw)
    text = raw.decode(enc, errors="replace")
    blocks = _split_sections(text.splitlines())

    kept_lines: list[str] = []
    for section_name, sec_lines in blocks:
        if section_name is not None and section_name.lower() == SHELL_SECTION.lower():
            header = sec_lines[0]
            body = []
            for line in sec_lines[1:]:
                stripped = line.strip()
                if stripped and not stripped.startswith(";") and not stripped.startswith("#") and "=" in stripped:
                    key = stripped.split("=", 1)[0].strip().lower()
                    if key in ICON_KEYS:
                        continue
                body.append(line)
            if _has_meaningful_content([header, *body]):
                kept_lines.append(header)
                kept_lines.extend(body)
        else:
            if _has_meaningful_content(sec_lines):
                kept_lines.extend(sec_lines)

    if not any(line.strip() for line in kept_lines):
        make_writable(ini_path)
        ini_path.unlink(missing_ok=True)
        try:
            remove_attributes(folder_path, FILE_ATTRIBUTE_READONLY)
        except OSError:
            pass
        return True

    _write_desktop_ini_bytes(folder_path, "\n".join(kept_lines))
    return False


def restore_raw_desktop_ini(
    folder_path: Path,
    raw_bytes: bytes | None,
    desktop_ini_attrs: int,
    folder_attrs: int | None = None,
) -> None:
    """Restore an exact backed-up ``desktop.ini`` and original file/folder attributes."""
    ini_path = _desktop_ini_path(folder_path)
    if raw_bytes is None:
        if ini_path.exists():
            make_writable(ini_path)
            ini_path.unlink(missing_ok=True)
        if folder_attrs is not None:
            try:
                current = get_attributes(folder_path)
                if folder_attrs & FILE_ATTRIBUTE_READONLY:
                    set_attributes(folder_path, current | FILE_ATTRIBUTE_READONLY)
                else:
                    set_attributes(folder_path, current & ~FILE_ATTRIBUTE_READONLY)
            except OSError:
                pass
        return

    if ini_path.exists():
        make_writable(ini_path)
    ini_path.write_bytes(raw_bytes)
    try:
        set_attributes(ini_path, desktop_ini_attrs)
    except OSError:
        mark_desktop_ini(ini_path)

    if folder_attrs is not None:
        try:
            current = get_attributes(folder_path)
            if folder_attrs & FILE_ATTRIBUTE_READONLY:
                set_attributes(folder_path, current | FILE_ATTRIBUTE_READONLY)
            else:
                set_attributes(folder_path, current & ~FILE_ATTRIBUTE_READONLY)
        except OSError:
            pass
