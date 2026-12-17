"""End-to-end integration tests for FolderCustomizer (apply, restore, batch, undo/redo)."""

from __future__ import annotations

from pathlib import Path

from pale.core.customizer import FolderCustomizer
from pale.core.models import CustomizationSpec, FolderStatus, IconMode
from pale.windows.desktop_ini import read_desktop_ini


def test_apply_reapply_restore_preserves_original_backup(qt_app, app_paths, tmp_path: Path) -> None:
    folder = tmp_path / "Work"
    folder.mkdir()
    sample_file = folder / "notes.txt"
    sample_file.write_text("important user content", encoding="utf-8")

    # Pre-existing desktop.ini configuration
    pre_ini = "[.ShellClassInfo]\r\nInfoTip=Pre-existing tip\r\n"
    (folder / "desktop.ini").write_bytes(pre_ini.encode("utf-8"))

    customizer = FolderCustomizer(app_paths)

    spec1 = CustomizationSpec(color_hex="#2D78DC", mode=IconMode.COLOR_ONLY)
    res1 = customizer.apply_to_folders([folder], spec1)
    assert res1.all_succeeded
    ico1 = res1.results[0].ico_path
    assert ico1 is not None and ico1.exists()

    # Re-apply a second color -> must generate a new ICO path and preserve original backup
    spec2 = CustomizationSpec(color_hex="#DC4D57", mode=IconMode.BADGE, builtin_icon_id="star")
    res2 = customizer.apply_to_folders([folder], spec2)
    assert res2.all_succeeded
    ico2 = res2.results[0].ico_path
    assert ico2 is not None and ico2 != ico1

    state = read_desktop_ini(folder)
    assert state.exists
    assert state.icon_resource == f"{ico2.resolve()},0"
    assert "InfoTip=Pre-existing tip" in (folder / "desktop.ini").read_bytes().decode("utf-16")

    # Restore must bring back exact pre-Pale desktop.ini and leave user contents untouched
    res_restore = customizer.restore_folders([folder])
    assert res_restore.all_succeeded
    assert (folder / "desktop.ini").read_bytes() == pre_ini.encode("utf-8")
    assert sample_file.read_text(encoding="utf-8") == "important user content"


def test_batch_apply_undo_redo_and_relocate(qt_app, app_paths, tmp_path: Path) -> None:
    f1 = tmp_path / "Alpha"
    f2 = tmp_path / "Beta"
    f1.mkdir()
    f2.mkdir()

    customizer = FolderCustomizer(app_paths)
    spec = CustomizationSpec(color_hex="#26A673", mode=IconMode.BADGE, builtin_icon_id="code")

    batch_res = customizer.apply_to_folders([f1, f2], spec)
    assert batch_res.all_succeeded
    assert len(batch_res.results) == 2
    assert (f1 / "desktop.ini").exists()
    assert (f2 / "desktop.ini").exists()

    # Undo batch apply -> both restored
    assert customizer.undo_manager.can_undo()
    undo_res = customizer.undo()
    assert undo_res.all_succeeded
    assert not (f1 / "desktop.ini").exists()
    assert not (f2 / "desktop.ini").exists()

    # Redo batch apply -> both customized again
    assert customizer.undo_manager.can_redo()
    redo_res = customizer.redo()
    assert redo_res.all_succeeded
    assert (f1 / "desktop.ini").exists()
    assert (f2 / "desktop.ini").exists()

    # Simulate user renaming f2 -> BetaMoved
    moved = tmp_path / "BetaMoved"
    f2.rename(moved)
    statuses = customizer.refresh_statuses()
    f2_rec = next(r for r in statuses if r.folder_path == str(f2.resolve()))
    assert f2_rec.status == FolderStatus.MISSING

    reloc = customizer.relocate_folder(f2.resolve(), moved)
    assert reloc.success is True
    assert customizer.history.get_folder(str(moved.resolve())) is not None

    # Unused icon cleanup & storage stats/optimize should report and prune unreferenced icons
    orphan = app_paths.icons_dir / "pale_deadbeef00000000.ico"
    orphan.write_bytes(b"unused" * 50)
    stats_before = customizer.get_storage_stats()
    assert stats_before.unused_icons_count >= 1
    assert stats_before.unused_icons_bytes >= 300
    removed, freed = customizer.optimize_storage()
    assert removed >= 1
    assert freed >= 300
    assert not orphan.exists()
    assert customizer.get_storage_stats().unused_icons_count == 0
