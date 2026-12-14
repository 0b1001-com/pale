"""Tests for Windows desktop.ini parsing, writing, preservation, and cleanup."""

from __future__ import annotations

from pathlib import Path

from pale.windows.attributes import (
    FILE_ATTRIBUTE_HIDDEN,
    FILE_ATTRIBUTE_READONLY,
    FILE_ATTRIBUTE_SYSTEM,
    get_attributes,
)
from pale.windows.desktop_ini import (
    read_desktop_ini,
    remove_icon_keys,
    restore_raw_desktop_ini,
    set_folder_icon,
)


def test_set_and_remove_desktop_ini_preserves_existing_sections(tmp_path: Path) -> None:
    folder = tmp_path / "My Folder"
    folder.mkdir()

    existing_ini = (
        "; User comment\r\n"
        "[.ShellClassInfo]\r\n"
        "LocalizedResourceName=@%SystemRoot%\\system32\\shell32.dll,-21790\r\n"
        "IconFile=old_icon.ico\r\n"
        "IconIndex=2\r\n"
        "[ViewState]\r\n"
        "Mode=4\r\n"
        "FolderType=Pictures\r\n"
    )
    ini_path = folder / "desktop.ini"
    ini_path.write_bytes(existing_ini.encode("utf-16"))

    ico_path = tmp_path / "custom.ico"
    ico_path.write_bytes(b"fake-ico")

    set_folder_icon(folder, ico_path)

    state = read_desktop_ini(folder)
    assert state.exists
    assert state.icon_resource == f"{ico_path.resolve()},0"
    assert state.icon_file is None
    assert state.icon_index is None

    decoded = ini_path.read_bytes().decode("utf-16")
    assert "; User comment" in decoded
    assert "LocalizedResourceName=@%SystemRoot%\\system32\\shell32.dll,-21790" in decoded
    assert "[ViewState]" in decoded
    assert "FolderType=Pictures" in decoded

    ini_attrs = get_attributes(ini_path)
    assert ini_attrs & FILE_ATTRIBUTE_HIDDEN
    assert ini_attrs & FILE_ATTRIBUTE_SYSTEM
    assert not (ini_attrs & FILE_ATTRIBUTE_READONLY)

    folder_attrs = get_attributes(folder)
    assert folder_attrs & FILE_ATTRIBUTE_READONLY

    # Removing Pale's icon keys should preserve non-icon sections instead of deleting desktop.ini
    deleted = remove_icon_keys(folder)
    assert deleted is False
    assert ini_path.exists()
    remaining = ini_path.read_bytes().decode("utf-16")
    assert "IconResource" not in remaining
    assert "LocalizedResourceName=@%SystemRoot%\\system32\\shell32.dll,-21790" in remaining
    assert "FolderType=Pictures" in remaining


def test_remove_empty_desktop_ini_deletes_file(tmp_path: Path) -> None:
    folder = tmp_path / "Unicode_Ordner_日本語"
    folder.mkdir()
    ico_path = tmp_path / "folder.ico"
    ico_path.write_bytes(b"fake")

    set_folder_icon(folder, ico_path)
    assert (folder / "desktop.ini").exists()

    deleted = remove_icon_keys(folder)
    assert deleted is True
    assert not (folder / "desktop.ini").exists()
    folder_attrs = get_attributes(folder)
    assert not (folder_attrs & FILE_ATTRIBUTE_READONLY)


def test_restore_raw_desktop_ini_exact_bytes(tmp_path: Path) -> None:
    folder = tmp_path / "RestoreRaw"
    folder.mkdir()
    original_bytes = "[.ShellClassInfo]\r\nInfoTip=Original tip\r\n".encode("utf-8")
    ini_path = folder / "desktop.ini"
    ini_path.write_bytes(original_bytes)

    ico_path = tmp_path / "new.ico"
    ico_path.write_bytes(b"fake")
    set_folder_icon(folder, ico_path)
    assert ini_path.read_bytes() != original_bytes

    restore_raw_desktop_ini(
        folder,
        raw_bytes=original_bytes,
        desktop_ini_attrs=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM,
        folder_attrs=0,
    )
    assert ini_path.read_bytes() == original_bytes
