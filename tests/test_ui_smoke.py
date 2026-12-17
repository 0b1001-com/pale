"""Headless UI smoke tests for redesigned Pale UI, OFL fonts, ColorPickerDialog, Badge, Text, Presets, and Sidebar."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton

from pale.config.paths import resource_path
from pale.core.models import FOLDER_STYLES, CustomizationSpec, IconMode, TintMode
from pale.ui.fonts import load_bundled_fonts
from pale.ui.main_window import MainWindow
from pale.ui.widgets.color_panel import (
    BASIC_COLORS,
    ColorPickerDialog,
    ColorSpectrumBox,
    LuminanceBar,
)


def test_uploaded_svg_assets_and_bundled_fonts(qt_app) -> None:
    root = Path(__file__).resolve().parent.parent
    assert not (root / "pale_logo.svg").exists()
    assert not (root / "pale_symbol_logo.svg").exists()
    assert not (root / "icon_icon.svg").exists()
    assert not (root / "presets_icon.svg").exists()

    assert resource_path("assets/pale_wordmark.svg").exists()
    assert resource_path("assets/pale_symbol_logo.svg").exists()
    assert resource_path("assets/ui/icon_icon.svg").exists()
    assert resource_path("assets/ui/presets_icon.svg").exists()

    app_ico = resource_path("assets/app_icon.ico")
    assert app_ico.exists()
    with Image.open(app_ico) as ico:
        sizes = ico.info.get("sizes")
        assert sizes is not None
        assert (256, 256) in sizes
        assert (16, 16) in sizes

    fonts = load_bundled_fonts()
    assert "Archivo" in fonts


def test_color_inspector_and_reusable_dialog(qt_app, app_paths) -> None:
    win = MainWindow(paths=app_paths)
    panel = win.workspace.color_panel
    assert isinstance(panel.spectrum, ColorSpectrumBox)
    assert isinstance(panel.lum_bar, LuminanceBar)
    assert len(panel._basic_swatches) == len(BASIC_COLORS) == 48

    panel._hex_input.setText("#97ffaf")
    panel._on_hex_finished()
    assert panel.current_color() == "#97FFAF"

    panel.spectrum._pick_at(QPointF(20, 20))
    after_spec = panel.current_color()
    panel.lum_bar._pick_at(QPointF(5, 110))
    assert panel.current_color() != after_spec

    target_hex = panel.current_color()
    panel.add_current_to_custom()
    assert panel.custom_colors()[0] == target_hex
    assert win.settings.custom_colors[0] == target_hex

    # Reusable draggable ColorPickerDialog for Text & Badge emits live color_changed
    dlg = ColorPickerDialog(initial_color="#123456", custom_colors=panel.custom_colors())
    live_seen: list[str] = []
    dlg.color_changed.connect(live_seen.append)
    assert dlg.selected_color() == "#123456"
    dlg.panel.set_color("#ABCDEF")
    assert dlg.selected_color() == "#ABCDEF"
    assert live_seen == ["#ABCDEF"]
    dlg.close()
    win.close()


def test_single_folder_drop_tools_presets_sidebar_and_restore(
    qt_app, app_paths, tmp_path: Path, monkeypatch
) -> None:
    f1 = tmp_path / "FolderAlpha"
    f2 = tmp_path / "FolderBeta"
    f1.mkdir()
    f2.mkdir()

    win = MainWindow(paths=app_paths)
    win.show()
    qt_app.processEvents()

    # Window default & maximum size capped cleanly
    assert win.maximumWidth() <= 1160
    assert win.maximumHeight() <= 760

    # History page has no "Recent Customizations" title or "Check Folder Statuses" button
    assert not hasattr(win.history_page, "_refresh_btn")
    history_labels = [lbl.text() for lbl in win.history_page.findChildren(QLabel)]
    assert "Recent Customizations" not in history_labels

    # Sidebar has no theme toggle
    assert not hasattr(win.sidebar, "_theme_btn")

    ws = win.workspace

    # Empty Presets text has no "Click [ save as preset ]..."
    preset_labels = [lbl.text() for lbl in ws.presets_panel.findChildren(QLabel)]
    assert "No saved presets yet." in preset_labels

    # Font dropdown is scrollable (maxVisibleItems <= 5)
    assert ws.text_panel._font_combo.maxVisibleItems() <= 5

    # No toast banner exists
    assert not hasattr(win, "_toast")

    # Empty state prompt includes "or click to browse", inspector hidden
    assert ws._stage_stack.currentIndex() == 0
    assert "or click to browse" in ws._empty_drop_btn.text()
    assert ws._inspector_wrap.isVisible() is False

    # Dock uses "Badge" (not "Icon")
    assert "badge" in ws._dock_buttons
    assert "icon" not in ws._dock_buttons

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

    # Single-folder selection replaces previous selection
    _drop_onto(ws._stage, [f1])
    assert ws.selected_folders() == [f1.resolve()]
    assert ws._target_lbl.text() == "FolderAlpha"
    assert not hasattr(ws, "_add_more_btn")
    assert not hasattr(ws, "_clear_btn")

    _drop_onto(win, [f2])
    assert ws.selected_folders() == [f2.resolve()]
    assert ws._target_lbl.text() == "FolderBeta"

    assert ws._stage_stack.currentIndex() == 1
    assert ws._inspector_wrap.isVisible() is True
    assert ws._inspector_stack.currentIndex() == 0

    # Active dock button underlines label text only
    assert ws._dock_buttons["color"]._text_lbl.font().underline() is True
    assert ws._dock_buttons["text"]._text_lbl.font().underline() is False

    # Switch folder styles immediately
    for style in FOLDER_STYLES:
        ws._style_buttons[style].click()
        assert win.current_spec().folder_style == style

    # Text tool: OFL fonts, size slider only, X/Y position sliders, no Bold button, Remove Text
    ws.set_active_tool("text")
    assert ws._dock_buttons["text"]._text_lbl.font().underline() is True
    assert ws._dock_buttons["color"]._text_lbl.font().underline() is False
    assert ws._inspector_stack.currentIndex() == 1
    assert not hasattr(ws.text_panel, "_size_combo")
    assert not hasattr(ws.text_panel, "_bold_btn")

    ws._inline_text_edit.setText("Projects")
    ws._on_inline_text_edited("Projects")
    ws.text_panel._size_slider.setValue(22)
    ws.text_panel._ox_slider.setValue(10)
    ws.text_panel._oy_slider.setValue(-8)
    assert win.current_spec().text_content == "Projects"
    assert win.current_spec().text_size == 22
    assert win.current_spec().text_offset_x == 10
    assert win.current_spec().text_offset_y == -8

    ws.text_panel._remove_btn.click()
    assert win.current_spec().text_content == ""

    # Badge tool: no Replace Icon mode, no source text label, Remove Badge
    ws.set_active_tool("badge")
    assert ws._inspector_stack.currentIndex() == 2
    assert not hasattr(ws.icon_panel, "_mode_buttons")
    assert not hasattr(ws.icon_panel, "_source_label")

    ws.icon_panel._select_builtin("bolt")
    assert win.current_spec().mode == IconMode.BADGE
    assert win.current_spec().builtin_icon_id == "bolt"

    # Change color, apply to folder -> apply button keeps text and becomes inactive (disabled)
    ws.set_active_tool("color")
    ws.color_panel.set_color("#2D78DC")
    assert ws.is_applied() is False
    assert ws._apply_btn.isEnabled() is True
    win.apply_current_spec()
    assert (f2 / "desktop.ini").exists()
    assert ws.is_applied() is True
    assert ws._apply_btn.text() == "[ apply to folder ]"
    assert ws._apply_btn.isEnabled() is False

    # Editing color re-enables apply button
    ws.color_panel.set_color("#26A673")
    assert ws.is_applied() is False
    assert ws._apply_btn.isEnabled() is True

    # Re-apply, then drop an uncustomized folder (f1) -> resets to default style!
    win.apply_current_spec()
    assert ws.is_applied() is True

    _drop_onto(ws._stage, [f1])
    assert win.current_spec().color_hex == CustomizationSpec().color_hex
    assert win.current_spec().folder_style == CustomizationSpec().folder_style
    assert ws.is_applied() is False

    # Drop previously customized f2 back -> loads f2's saved spec & inactive apply button
    _drop_onto(ws._stage, [f2])
    assert win.current_spec().color_hex == "#26A673"
    assert ws.is_applied() is True

    win.undo_last_action()
    assert (f2 / "desktop.ini").exists()
    assert win.current_spec().color_hex == "#2D78DC"
    assert ws.is_applied() is True

    win.undo_last_action()
    assert not (f2 / "desktop.ini").exists()
    assert win.current_spec().color_hex == CustomizationSpec().color_hex
    assert ws.is_applied() is False

    win.redo_last_action()
    assert (f2 / "desktop.ini").exists()
    assert win.current_spec().color_hex == "#2D78DC"
    assert win.current_spec().mode == IconMode.BADGE

    # History page rows have only Re-edit / Remove (no Open, Restore, or Active pill)
    win._switch_page("history")
    history_btn_texts = [b.text() for b in win.history_page.findChildren(QPushButton)]
    history_lbl_texts = [lbl.text() for lbl in win.history_page.findChildren(QLabel)]
    assert "Restore" not in history_btn_texts
    assert "Open" not in history_btn_texts
    assert "Active" not in history_lbl_texts
    assert "Re-edit" in history_btn_texts
    assert "Remove" in history_btn_texts
    win._switch_page("customize")

    # Presets inspector: only Apply and Delete (with confirmation) per preset
    saved_preset = win.customizer.presets.save_preset("Blue Bolt", win.current_spec())
    win._refresh_presets()
    ws.set_active_tool("presets")
    assert ws._inspector_stack.currentIndex() == 3
    preset_btn_texts = [b.text() for b in ws.presets_panel.findChildren(QPushButton)]
    assert "Apply" in preset_btn_texts
    assert "Delete" in preset_btn_texts
    assert "Remove" not in preset_btn_texts

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.No)
    ws.presets_panel._confirm_delete(saved_preset)
    assert len(win.customizer.presets.list_presets()) == 1

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.Yes)
    ws.presets_panel._confirm_delete(saved_preset)
    assert len(win.customizer.presets.list_presets()) == 0

    # Remove Badge
    ws.set_active_tool("badge")
    ws.icon_panel.remove_badge()
    assert win.current_spec().mode == IconMode.COLOR_ONLY

    # Restore Original resets preview to default Windows folder
    win.restore_selected_folders()
    assert not (f2 / "desktop.ini").exists()
    default_spec = CustomizationSpec()
    assert win.current_spec().color_hex == default_spec.color_hex
    assert win.current_spec().folder_style == default_spec.folder_style
    assert win.current_spec().mode == default_spec.mode

    # Sidebar underline tracks active tab, Settings shows cache stats & Clear Cache, collapse hides all but hamburger
    assert win.sidebar._buttons["customize"].font().underline() is True
    assert win.sidebar._buttons["settings"].font().underline() is False
    win._switch_page("settings")
    assert win.sidebar._buttons["customize"].font().underline() is False
    assert win.sidebar._buttons["settings"].font().underline() is True
    assert win.settings_page._storage_stats_lbl.text().startswith("Cache:")
    assert win.settings_page._clear_cache_btn.text() == "Clear Cache"
    settings_btn_texts = [b.text() for b in win.settings_page.findChildren(QPushButton)]
    assert "Open Data Folder" not in settings_btn_texts
    assert "Open Log Folder" not in settings_btn_texts
    assert "Refresh Explorer Icons" in settings_btn_texts
    settings_labels = [lbl.text() for lbl in win.settings_page.findChildren(QLabel)]
    assert any("Pale v2.0.0" in t for t in settings_labels)

    win.settings_page._clear_cache_btn.click()
    assert win.settings_page._optimize_status_lbl.isHidden() is False

    # Remove folder button beside Undo/Redo clears selection and returns to drag/browse stage
    win._switch_page("customize")
    assert ws._remove_folder_btn.isHidden() is False
    ws._remove_folder_btn.click()
    assert ws.selected_folders() == []
    assert ws._stage_stack.currentIndex() == 0
    assert ws._inspector_wrap.isVisible() is False

    win.sidebar.toggle_collapsed()
    assert win.sidebar.is_collapsed() is True
    assert win.sidebar._toggle_btn.isHidden() is False
    assert win.sidebar._buttons["customize"].isHidden() is True
    assert win.sidebar._buttons["history"].isHidden() is True
    assert win.sidebar._buttons["settings"].isHidden() is True

    win.close()
