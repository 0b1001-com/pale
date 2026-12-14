"""Headless UI smoke tests for Pale MainWindow, ColorWheel, Logo, and Drag-and-Drop."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

from pale.config.paths import resource_path
from pale.core.models import IconMode
from pale.ui.main_window import MainWindow
from pale.ui.widgets.color_panel import ColorWheelWidget


def test_logo_assets_and_ico_sizes() -> None:
    logo_svg = resource_path("assets/pale_logo.svg")
    app_ico = resource_path("assets/app_icon.ico")
    assert logo_svg.exists()
    assert app_ico.exists()

    with Image.open(app_ico) as ico:
        sizes = ico.info.get("sizes")
        assert sizes is not None
        assert (256, 256) in sizes
        assert (16, 16) in sizes


def test_color_wheel_hex_rgb_sync(qt_app, app_paths) -> None:
    win = MainWindow(paths=app_paths)
    panel = win.color_panel
    assert isinstance(panel.wheel, ColorWheelWidget)
    assert not hasattr(panel, "_palette_buttons")

    # Setting HEX updates RGB and brightness
    panel._hex_input.setText("#336699")
    panel._on_hex_finished()
    assert panel.current_color() == "#336699"
    assert [s.value() for s in panel._rgb_spins] == [0x33, 0x66, 0x99]

    # Updating RGB updates HEX
    panel._rgb_spins[0].setValue(200)
    assert panel.current_color() == "#C86699"

    # Clicking the wheel updates color
    panel.wheel._pick_at(QPointF(panel.wheel.width() * 0.85, panel.wheel.height() * 0.5))
    assert panel.current_color() != "#C86699"
    win.close()


def test_folder_drag_and_drop(qt_app, app_paths, tmp_path: Path) -> None:
    f1 = tmp_path / "DropOne"
    f2 = tmp_path / "DropTwo"
    f3 = tmp_path / "DropThree"
    for f in (f1, f2, f3):
        f.mkdir()

    win = MainWindow(paths=app_paths)
    fp = win.folder_panel

    # Tree must have dragging enabled and Queue list must accept drops
    assert fp._tree.dragEnabled() is True
    assert fp._queue_list.acceptDrops() is True
    assert fp._queue_list.viewport().acceptDrops() is True

    def _drop_onto(widget, paths: list[Path]) -> None:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        pos = QPointF(10, 10)
        enter_ev = QDragEnterEvent(
            pos,
            Qt.DropAction.CopyAction | Qt.DropAction.MoveAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.dragEnterEvent(enter_ev)
        assert enter_ev.isAccepted()

        move_ev = QDragMoveEvent(
            pos,
            Qt.DropAction.CopyAction | Qt.DropAction.MoveAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.dragMoveEvent(move_ev)
        assert move_ev.isAccepted()

        drop_ev = QDropEvent(
            pos,
            Qt.DropAction.CopyAction | Qt.DropAction.MoveAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.dropEvent(drop_ev)
        assert drop_ev.isAccepted()

    _drop_onto(fp._queue_list, [f1])
    _drop_onto(fp, [f2])
    _drop_onto(win, [f3])

    selected = {p.resolve() for p in fp.selected_folders()}
    assert selected == {f1.resolve(), f2.resolve(), f3.resolve()}
    win.close()


def test_main_window_workflow_smoke(qt_app, app_paths, tmp_path: Path) -> None:
    target = tmp_path / "SampleProject"
    target.mkdir()

    win = MainWindow(paths=app_paths)
    win.show()
    qt_app.processEvents()

    # Add folder & customize color + badge
    added = win.folder_panel.add_folders([target])
    assert added == 1

    win.color_panel.set_color("#2D78DC")
    win.icon_panel._select_builtin("code")
    win._on_spec_changed()
    win.preview_panel.render_immediately(win.current_spec())

    spec = win.current_spec()
    assert spec.color_hex == "#2D78DC"
    assert spec.mode == IconMode.BADGE
    assert spec.builtin_icon_id == "code"

    # Apply via UI method
    win.apply_current_spec()
    assert (target / "desktop.ini").exists()
    assert win.customizer.undo_manager.can_undo()

    # Save preset
    win.customizer.presets.save_preset("Blue Code", spec)
    win._refresh_presets()
    assert len(win.customizer.presets.list_presets()) == 1

    # Switch theme & pages
    win.toggle_theme()
    assert win.settings.theme == "dark"
    win._switch_page("history")
    win._switch_page("presets")
    win._switch_page("settings")
    win._switch_page("customize")

    # Restore via UI method
    win.restore_selected_folders()
    assert not (target / "desktop.ini").exists()

    win.close()
