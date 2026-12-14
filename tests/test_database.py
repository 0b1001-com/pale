"""Tests for SQLite repositories (history and presets)."""

from __future__ import annotations

from pale.core.models import CustomizationSpec, FolderStatus, IconMode
from pale.db.database import Database
from pale.db.history_repo import HistoryRepository
from pale.db.preset_repo import PresetRepository


def test_history_repository_crud_and_relocate(app_paths) -> None:
    db = Database(app_paths.db_path)
    repo = HistoryRepository(db)

    spec = CustomizationSpec(color_hex="#DC4D57", mode=IconMode.BADGE, builtin_icon_id="heart")
    rec = repo.upsert_folder(
        folder_path="C:\\Users\\Test\\Projects",
        folder_name="Projects",
        status=FolderStatus.ACTIVE,
        spec=spec,
        ico_path="C:\\Data\\pale_123.ico",
        backup_id="bkp1",
    )
    assert rec.folder_name == "Projects"
    assert rec.status == FolderStatus.ACTIVE
    assert rec.spec.color_hex == "#DC4D57"

    assert repo.referenced_ico_paths() == {"C:\\Data\\pale_123.ico"}

    ok = repo.relocate_folder(
        "C:\\Users\\Test\\Projects",
        "C:\\Users\\Test\\ProjectsRenamed",
        "ProjectsRenamed",
        FolderStatus.ACTIVE,
    )
    assert ok is True
    assert repo.get_folder("C:\\Users\\Test\\Projects") is None
    moved = repo.get_folder("C:\\Users\\Test\\ProjectsRenamed")
    assert moved is not None
    assert moved.backup_id == "bkp1"

    event_id = repo.record_event("C:\\Users\\Test\\ProjectsRenamed", "apply", spec, "C:\\Data\\pale_123.ico")
    assert event_id > 0
    events = repo.list_events()
    assert len(events) == 1
    assert events[0].action == "apply"


def test_preset_repository_crud(app_paths) -> None:
    db = Database(app_paths.db_path)
    repo = PresetRepository(db)

    spec = CustomizationSpec(color_hex="#26A673", mode=IconMode.BADGE, builtin_icon_id="code")
    saved = repo.save_preset("Dev Green", spec)
    assert saved.name == "Dev Green"

    # Saving same name updates cleanly
    spec2 = CustomizationSpec(color_hex="#855CE0", mode=IconMode.COLOR_ONLY)
    updated = repo.save_preset("Dev Green", spec2)
    assert updated.id == saved.id
    assert updated.spec.color_hex == "#855CE0"

    renamed = repo.rename_preset(saved.id, "Violet Minimal")
    assert renamed is not None
    assert renamed.name == "Violet Minimal"
    assert len(repo.list_presets()) == 1

    assert repo.delete_preset(saved.id) is True
    assert repo.list_presets() == []
