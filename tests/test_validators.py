"""Tests for folder safety validators."""

from __future__ import annotations

from pathlib import Path

from pale.core.validators import validate_folder_target


def test_rejects_drive_root_and_system_dirs(tmp_path: Path) -> None:
    assert validate_folder_target(Path("C:\\")).valid is False
    assert validate_folder_target(Path("C:\\Windows")).valid is False
    assert validate_folder_target(Path("C:\\Windows\\System32")).valid is False

    file_target = tmp_path / "not_a_dir.txt"
    file_target.write_text("hi", encoding="utf-8")
    assert validate_folder_target(file_target).valid is False

    missing = tmp_path / "does_not_exist"
    assert validate_folder_target(missing).valid is False

    valid_dir = tmp_path / "SafeFolder"
    valid_dir.mkdir()
    assert validate_folder_target(valid_dir).valid is True
