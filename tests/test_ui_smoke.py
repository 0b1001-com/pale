"""Headless UI smoke tests for redesigned Pale UI, Color Inspector, Text, Styles, and Drag-and-Drop."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

from pale.config.paths import resource_path
from pale.core.models import FOLDER_STYLES, IconMode
from pale.ui.main_window import MainWindow
from pale.ui.widgets.color_panel import BASIC_COLORS, ColorSpectrumBox, LuminanceBar


def test_brand_assets_and_ico_sizes() -> None:
    logo_svg = resource_path("assets/pale_logo.svg")
    wordmark_svg = resource_path("assets/pale_wordmark.svg")
    app_ico = resource_path("assets/app_icon.ico")
    assert logo_svg.exists()
    assert wordmark_svg.exists()
    assert app_ico.exists()

    with Image.open(app_ico) as ico:
        sizes = ico.info.get("sizes")
        assert sizes is not None
        assert (256, 256) in sizes
        assert (16, 16) in sizes


def test_color_inspector_sync_and_custom_colors(qt_app, app_paths) -> None:
    win = MainWindow(paths=app_paths)
    panel = win.workspace.color_panel
    assert isinstance(panel.spectrum, ColorSpectrumBox)
    assert isinstance(panel.lum_bar, LuminanceBar)
    assert len(panel._basic_swatches) == len(BASIC_COLORS) == 48

    # HTML hex input updates active color
    panel._hex_input.setText("#97ffaf")
    panel._on_hex_finished()
    assert panel.current_color() == "#97FFAF"

    # Spectrum and luminance bar interactions update color
    panel.spectrum._pick_at(QPointF(20, 20))
    after_spec = panel.current_color()
    panel.lum_bar._pick_at(QPointF(5, 110))
    assert panel.current_color() != after_spec

    # Add to Custom Colors persists via settings
    target_hex = panel.current_color()
    panel.add_current_to_custom()
    assert panel.custom_colors()[0] == target_hex
    assert win.settings.custom_colors[0] == target_hex
    win.close()


def test_folder_drag_drop_reveals_color_and_supports_all_tools(qt_app, app_paths, tmp_path: Path) -> None:
    f1 = tmp_path / "DropOne"
    f2 = tmp_path / "DropTwo"
    f1.mkdir()
    f2.mkdir()

    win = MainWindow(paths=app_paths)
    win.show()
    qt_app.processEvents()

    ws = win.workspace

    # Empty initial state: inspector hidden, empty prompt visible
    assert ws._stage_stack.currentIndex() == 0
    assert ws._inspector_wrap.isVisible() is False

    def _drop_onto(widget, paths: list[Path]) -> None:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        pos = QPointF(20, 20)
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

    _drop_onto(ws._stage, [f1])
    _drop_onto(win, [f2])

    assert {p.resolve() for p in ws.selected_folders()} == {f1.resolve(), f2.resolve()}
    assert ws._stage_stack.currentIndex() == 1
    assert ws._inspector_wrap.isVisible() is True
    assert ws._inspector_stack.currentIndex() == 0  # Color opened by default

    # Switch folder styles
    for style in FOLDER_STYLES:
        ws._style_buttons[style].click()
        assert win.current_spec().folder_style == style

    # Switch to Text tool -> inline edit text overlay appears & syncs with TextPanel
    ws.set_active_tool("text")
    assert ws._inspector_stack.currentIndex() == 1
    assert ws._inline_text_edit.isVisible() is True
    ws._inline_text_edit.setText("Projects")
    ws._on_inline_text_edited("Projects")
    ws.text_panel._size_combo.setCurrentText("20")
    assert win.current_spec().text_content == "Projects"
    assert win.current_spec().text_size == 20

    # Remove Text clears text
    ws.text_panel._remove_btn.click()
    assert win.current_spec().text_content == ""
    assert ws._inline_text_edit.text() == ""

    # Switch to Icon tool, select built-in icon, then Remove Icon
    ws.set_active_tool("icon")
    assert ws._inspector_stack.currentIndex() == 2
    ws.icon_panel._select_builtin("bolt")
    assert win.current_spec().mode == IconMode.BADGE
    assert win.current_spec().builtin_icon_id == "bolt"

    # Apply to folders
    win.apply_current_spec()
    assert (f1 / "desktop.ini").exists()
    assert (f2 / "desktop.ini").exists()
    assert win.customizer.undo_manager.can_undo()

    # Save preset & check Presets inspector
    win.customizer.presets.save_preset("Bolt Gold", win.current_spec())
    win._refresh_presets()
    ws.set_active_tool("presets")
    assert ws._inspector_stack.currentIndex() == 3
    assert len(win.customizer.presets.list_presets()) == 1

    # Remove Icon reverts to COLOR_ONLY
    ws.set_active_tool("icon")
    ws.icon_panel.remove_icon()
    assert win.current_spec().mode == IconMode.COLOR_ONLY

    # Undo & Redo
    win.undo_last_action()
    assert not (f1 / "desktop.ini").exists()
    win.redo_last_action()
    assert (f1 / "desktop.ini").exists()

    # Restore Original
    win.restore_selected_folders()
    assert not (f1 / "desktop.ini").exists()
    assert not (f2 / "desktop.ini").exists()

    # Collapse sidebar & switch pages
    win.sidebar.toggle_collapsed()
    assert win.sidebar.is_collapsed() is True
    win.toggle_theme()
    assert win.settings.theme == "dark"
    win._switch_page("history")
    win._switch_page("settings")
    win._switch_page("customize")

    win.close()
