"""Main application window composing navigation, customize workspace, presets, history, and settings."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pale import APP_NAME
from pale.config.paths import AppPaths, resource_path
from pale.config.settings import AppSettings
from pale.core.customizer import FolderCustomizer
from pale.core.models import CustomizationSpec, HistoryRecord, PresetRecord
from pale.ui.theme import apply_theme
from pale.ui.widgets.color_panel import ColorPanel
from pale.ui.widgets.folder_panel import FolderPanel
from pale.ui.widgets.history_page import HistoryPage
from pale.ui.widgets.icon_panel import IconPanel
from pale.ui.widgets.presets_page import PresetsPage
from pale.ui.widgets.preview_panel import PreviewPanel
from pale.ui.widgets.settings_page import SettingsPage
from pale.ui.widgets.sidebar import SidebarNav
from pale.windows.shell_notify import notify_shell_global_refresh


class MainWindow(QMainWindow):
    """Pale primary desktop window."""

    def __init__(
        self,
        paths: AppPaths | None = None,
        settings: AppSettings | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.paths = paths or AppPaths.resolve()
        self.paths.ensure_dirs()
        self.settings = settings or AppSettings.load(self.paths.settings_path)
        self.customizer = FolderCustomizer(self.paths)

        self.setWindowTitle(APP_NAME)
        self.resize(1180, 740)
        self.setMinimumSize(960, 620)
        self.setAcceptDrops(True)

        icon_file = resource_path("assets/app_icon.ico")
        if icon_file.exists():
            self.setWindowIcon(QIcon(str(icon_file)))

        root = QWidget()
        root.setObjectName("MainRoot")
        self.setCentralWidget(root)

        outer_layout = QHBoxLayout(root)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # Collapsible sidebar
        self.sidebar = SidebarNav(collapsed=self.settings.sidebar_collapsed)
        self.sidebar.page_requested.connect(self._switch_page)
        self.sidebar.theme_toggle_requested.connect(self.toggle_theme)
        self.sidebar.collapse_toggled.connect(self._on_sidebar_toggled)
        outer_layout.addWidget(self.sidebar)

        # Right content area + non-blocking status toast
        right_col = QWidget()
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)

        self._toast = QFrame()
        self._toast.setObjectName("ToastBanner")
        self._toast.setVisible(False)
        toast_l = QHBoxLayout(self._toast)
        toast_l.setContentsMargins(12, 7, 12, 7)
        self._toast_label = QLabel("")
        toast_l.addWidget(self._toast_label, 1)
        toast_wrap = QHBoxLayout()
        toast_wrap.setContentsMargins(16, 0, 16, 10)
        toast_wrap.addWidget(self._toast)
        right_layout.addLayout(toast_wrap)

        outer_layout.addWidget(right_col, 1)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(4500)
        self._toast_timer.timeout.connect(lambda: self._toast.setVisible(False))

        # Page 0: Customize workspace
        self._customize_page = self._build_customize_page()
        self.stack.addWidget(self._customize_page)

        # Page 1: Presets
        self.presets_page = PresetsPage(self.customizer.library)
        self.presets_page.load_preset_requested.connect(self._load_preset_into_editor)
        self.presets_page.apply_preset_requested.connect(self._apply_preset_to_selected)
        self.presets_page.rename_preset_requested.connect(self._rename_preset)
        self.presets_page.delete_preset_requested.connect(self._delete_preset)
        self.stack.addWidget(self.presets_page)

        # Page 2: History
        self.history_page = HistoryPage(self.customizer.library)
        self.history_page.restore_folder_requested.connect(self._restore_single_from_history)
        self.history_page.relocate_folder_requested.connect(self._relocate_from_history)
        self.history_page.reedit_folder_requested.connect(self._reedit_from_history)
        self.history_page.remove_record_requested.connect(self._remove_from_history)
        self.history_page.refresh_requested.connect(self._refresh_history)
        self.stack.addWidget(self.history_page)

        # Page 3: Settings
        self.settings_page = SettingsPage(self.paths, self.settings.theme)
        self.settings_page.theme_selected.connect(self.set_theme)
        self.settings_page.shell_refresh_requested.connect(self._on_shell_refresh)
        self.settings_page.cleanup_icons_requested.connect(self._on_cleanup_icons)
        self.stack.addWidget(self.settings_page)

        self._setup_shortcuts()
        self.set_theme(self.settings.theme, save=False)
        self._refresh_presets()
        self._refresh_history()
        self._sync_undo_redo()

    def _build_customize_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        top_bar = QHBoxLayout()
        title = QLabel("Customize Folders")
        title.setObjectName("PageTitle")
        top_bar.addWidget(title)
        top_bar.addStretch()
        hint = QLabel("Tip: Drag & drop folders anywhere, pick a color or icon, then click Apply.")
        hint.setObjectName("MutedText")
        top_bar.addWidget(hint)
        layout.addLayout(top_bar)

        columns = QHBoxLayout()
        columns.setSpacing(12)

        # Left column: Folder browser + selection queue
        self.folder_panel = FolderPanel(initial_dir=self.settings.last_browse_dir)
        self.folder_panel.folders_changed.connect(self._on_folders_changed)
        self.folder_panel.status_message.connect(self.show_toast)
        columns.addWidget(self.folder_panel, 4)

        # Middle column: Color palettes + Icon & symbol controls
        mid_col = QVBoxLayout()
        mid_col.setSpacing(12)

        self.color_panel = ColorPanel()
        self.color_panel.color_changed.connect(lambda _c: self._on_spec_changed())
        mid_col.addWidget(self.color_panel)

        self.icon_panel = IconPanel(self.customizer.library)
        self.icon_panel.spec_changed.connect(self._on_spec_changed)
        mid_col.addWidget(self.icon_panel, 1)

        columns.addLayout(mid_col, 4)

        # Right column: Live preview + Apply/Restore/Undo/Redo
        self.preview_panel = PreviewPanel(self.customizer.library)
        self.preview_panel.apply_requested.connect(self.apply_current_spec)
        self.preview_panel.restore_requested.connect(self.restore_selected_folders)
        self.preview_panel.save_preset_requested.connect(self.save_current_as_preset)
        self.preview_panel.undo_requested.connect(self.undo_last_action)
        self.preview_panel.redo_requested.connect(self.redo_last_action)
        columns.addWidget(self.preview_panel, 3)

        layout.addLayout(columns, 1)
        return page

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence.StandardKey.Undo, self).activated.connect(self.undo_last_action)
        QShortcut(QKeySequence.StandardKey.Redo, self).activated.connect(self.redo_last_action)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self).activated.connect(self.redo_last_action)
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(self.folder_panel.open_add_dialog)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.save_current_as_preset)

    def current_spec(self) -> CustomizationSpec:
        icon_vals = self.icon_panel.values()
        return CustomizationSpec(
            color_hex=self.color_panel.current_color(),
            mode=icon_vals["mode"],
            icon_source=icon_vals["icon_source"],
            builtin_icon_id=icon_vals["builtin_icon_id"],
            scale=icon_vals["scale"],
            padding=icon_vals["padding"],
            offset_x=icon_vals["offset_x"],
            offset_y=icon_vals["offset_y"],
            tint_mode=icon_vals["tint_mode"],
            tint_color_hex=icon_vals["tint_color_hex"],
        )

    def load_spec_into_editor(self, spec: CustomizationSpec) -> None:
        self.color_panel.set_color(spec.color_hex, emit=False)
        self.icon_panel.load_values(
            mode=spec.mode,
            builtin_icon_id=spec.builtin_icon_id,
            icon_source=spec.icon_source,
            scale=spec.scale,
            padding=spec.padding,
            offset_x=spec.offset_x,
            offset_y=spec.offset_y,
            tint_mode=spec.tint_mode,
            tint_color_hex=spec.tint_color_hex,
        )
        self.preview_panel.render_immediately(spec)

    def _on_spec_changed(self) -> None:
        self.preview_panel.update_spec(self.current_spec())

    def _on_folders_changed(self, folders: list[Path]) -> None:
        self.preview_panel.set_selected_folders(folders)
        self.settings.last_browse_dir = self.folder_panel.last_browse_dir()
        self.settings.save(self.paths.settings_path)

    def apply_current_spec(self) -> None:
        folders = self.folder_panel.selected_folders()
        if not folders:
            self.show_toast("Select at least one folder first.", is_error=True)
            return

        spec = self.current_spec()
        result = self.customizer.apply_to_folders(folders, spec)
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary, is_error=bool(result.failed and not result.succeeded))

        if result.failed:
            details = "\n".join(f"• {r.folder_path}: {r.message}" for r in result.failed[:5])
            QMessageBox.warning(self, "Some Folders Could Not Be Customized", details)

    def restore_selected_folders(self) -> None:
        folders = self.folder_panel.selected_folders()
        if not folders:
            self.show_toast("Select at least one folder first.", is_error=True)
            return

        result = self.customizer.restore_folders(folders)
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary, is_error=bool(result.failed and not result.succeeded))

    def undo_last_action(self) -> None:
        if not self.customizer.undo_manager.can_undo():
            return
        result = self.customizer.undo()
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary)

    def redo_last_action(self) -> None:
        if not self.customizer.undo_manager.can_redo():
            return
        result = self.customizer.redo()
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary)

    def save_current_as_preset(self) -> None:
        name, ok = QInputDialog.getText(self, "Save Preset", "Preset name:")
        if not ok or not name.strip():
            return
        try:
            self.customizer.presets.save_preset(name.strip(), self.current_spec())
        except ValueError as exc:
            self.show_toast(str(exc), is_error=True)
            return
        self._refresh_presets()
        self.show_toast(f"Saved preset '{name.strip()}'.")

    def _load_preset_into_editor(self, preset: PresetRecord) -> None:
        self.load_spec_into_editor(preset.spec)
        self._switch_page("customize")
        self.sidebar.set_current_page("customize")
        self.show_toast(f"Loaded preset '{preset.name}'.")

    def _apply_preset_to_selected(self, preset: PresetRecord) -> None:
        folders = self.folder_panel.selected_folders()
        if not folders:
            self._load_preset_into_editor(preset)
            self.show_toast("Loaded preset. Select folders to apply it.", is_error=False)
            return
        self.load_spec_into_editor(preset.spec)
        result = self.customizer.apply_to_folders(folders, preset.spec)
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary)

    def _rename_preset(self, preset_id: int, new_name: str) -> None:
        try:
            self.customizer.presets.rename_preset(preset_id, new_name)
            self._refresh_presets()
            self.show_toast(f"Renamed preset to '{new_name}'.")
        except Exception as exc:
            self.show_toast(f"Could not rename preset: {exc}", is_error=True)

    def _delete_preset(self, preset_id: int) -> None:
        self.customizer.presets.delete_preset(preset_id)
        self._refresh_presets()
        self.show_toast("Deleted preset.")

    def _restore_single_from_history(self, folder_path: str) -> None:
        result = self.customizer.restore_folders([Path(folder_path)])
        self.folder_panel.refresh_queue_icons()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary, is_error=bool(result.failed))

    def _relocate_from_history(self, old_path: str, new_path: str) -> None:
        res = self.customizer.relocate_folder(Path(old_path), Path(new_path))
        self._refresh_history()
        self.show_toast(res.message, is_error=not res.success)

    def _reedit_from_history(self, record: HistoryRecord) -> None:
        p = Path(record.folder_path)
        if p.exists() and p.is_dir():
            self.folder_panel.add_folders([p])
        self.load_spec_into_editor(record.spec)
        self._switch_page("customize")
        self.sidebar.set_current_page("customize")
        self.show_toast(f"Loaded '{record.folder_name}' settings into editor.")

    def _remove_from_history(self, folder_path: str) -> None:
        self.customizer.history.delete_folder(folder_path)
        self._refresh_history()
        self.show_toast("Removed entry from history.")

    def _refresh_presets(self) -> None:
        self.presets_page.set_presets(self.customizer.presets.list_presets())

    def _refresh_history(self) -> None:
        records = self.customizer.refresh_statuses()
        self.history_page.set_records(records)

    def _sync_undo_redo(self) -> None:
        self.preview_panel.set_undo_redo_state(
            self.customizer.undo_manager.can_undo(),
            self.customizer.undo_manager.can_redo(),
            self.customizer.undo_manager.undo_description(),
            self.customizer.undo_manager.redo_description(),
        )

    def _switch_page(self, page_key: str) -> None:
        mapping = {"customize": 0, "presets": 1, "history": 2, "settings": 3}
        idx = mapping.get(page_key, 0)
        if page_key == "history":
            self._refresh_history()
        elif page_key == "presets":
            self._refresh_presets()
        self.stack.setCurrentIndex(idx)

    def _on_sidebar_toggled(self, collapsed: bool) -> None:
        self.settings.sidebar_collapsed = collapsed
        self.settings.save(self.paths.settings_path)

    def toggle_theme(self) -> None:
        next_theme = "light" if self.settings.theme == "dark" else "dark"
        self.set_theme(next_theme)

    def set_theme(self, theme_name: str, save: bool = True) -> None:
        theme = "dark" if theme_name == "dark" else "light"
        self.settings.theme = theme
        app = QApplication.instance()
        if isinstance(app, QApplication):
            tokens = apply_theme(app, self, theme)
            self.icon_panel.set_theme_icon_color(tokens.text_primary)
        self.sidebar.set_theme_dark(theme == "dark")
        self.settings_page.set_theme_name(theme)
        if save:
            self.settings.save(self.paths.settings_path)

    def _on_shell_refresh(self) -> None:
        notify_shell_global_refresh()
        self.show_toast("Requested Windows Explorer to refresh folder icons.")

    def _on_cleanup_icons(self) -> None:
        removed = self.customizer.cleanup_unused_icons()
        self.show_toast(f"Cleaned up {removed} unused icon file{'s' if removed != 1 else ''}.")

    def show_toast(self, message: str, is_error: bool = False) -> None:
        self._toast_label.setText(message)
        if is_error:
            self._toast.setStyleSheet(
                "QFrame#ToastBanner { border: 1px solid #C42B1C; border-radius: 8px; }"
            )
        else:
            self._toast.setStyleSheet("")
        self._toast.setVisible(True)
        self._toast_timer.start()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        if not event.mimeData().hasUrls():
            event.ignore()
            return
        dropped = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if dropped:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self._switch_page("customize")
            self.sidebar.set_current_page("customize")
            self.folder_panel.add_folders(dropped)
        else:
            event.ignore()
