"""Main application window matching Pale's prototype layout and workflows."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtSvg import QSvgRenderer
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
from pale.ui.widgets.customize_workspace import CustomizeWorkspace
from pale.ui.widgets.history_page import HistoryPage
from pale.ui.widgets.settings_page import SettingsPage
from pale.ui.widgets.sidebar import SidebarNav
from pale.windows.shell_notify import notify_shell_global_refresh


def _render_wordmark_pixmap(svg_path: Path, width: int = 112, height: int = 42) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_path.read_bytes()))
    qimg = QImage(width * 2, height * 2, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(p, QRectF(0, 0, width * 2, height * 2))
    p.end()
    return QPixmap.fromImage(qimg).scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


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
        self.resize(1120, 720)
        self.setMinimumSize(900, 580)
        self.setAcceptDrops(True)

        icon_file = resource_path("assets/app_icon.ico")
        if icon_file.exists():
            self.setWindowIcon(QIcon(str(icon_file)))

        root = QWidget()
        root.setObjectName("MainRoot")
        self.setCentralWidget(root)

        outer_col = QVBoxLayout(root)
        outer_col.setContentsMargins(24, 18, 24, 12)
        outer_col.setSpacing(14)

        # Top header bar: Pale wordmark badge on left + bold condensed heading
        top_bar = QHBoxLayout()
        top_bar.setSpacing(28)

        wordmark_lbl = QLabel()
        wordmark_lbl.setFixedSize(112, 42)
        wordmark_path = resource_path("assets/pale_wordmark.svg")
        if wordmark_path.exists():
            wordmark_lbl.setPixmap(_render_wordmark_pixmap(wordmark_path, 112, 42))
        top_bar.addWidget(wordmark_lbl)

        self._hero_heading = QLabel("Customize Folders")
        self._hero_heading.setObjectName("HeroHeading")
        top_bar.addWidget(self._hero_heading)
        top_bar.addStretch()
        outer_col.addLayout(top_bar)

        # Body row: floating minimal sidebar + page stack
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 6, 0, 0)
        body_row.setSpacing(18)

        self.sidebar = SidebarNav(collapsed=self.settings.sidebar_collapsed)
        self.sidebar.page_requested.connect(self._switch_page)
        self.sidebar.theme_toggle_requested.connect(self.toggle_theme)
        self.sidebar.collapse_toggled.connect(self._on_sidebar_toggled)
        body_row.addWidget(self.sidebar)

        right_col = QWidget()
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)

        self._toast = QFrame()
        self._toast.setObjectName("ToastBanner")
        self._toast.setVisible(False)
        toast_l = QHBoxLayout(self._toast)
        toast_l.setContentsMargins(12, 6, 12, 6)
        self._toast_label = QLabel("")
        toast_l.addWidget(self._toast_label, 1)
        right_layout.addWidget(self._toast)

        body_row.addWidget(right_col, 1)
        outer_col.addLayout(body_row, 1)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(4500)
        self._toast_timer.timeout.connect(lambda: self._toast.setVisible(False))

        # Page 0: Customize Workspace
        self.workspace = CustomizeWorkspace(
            library=self.customizer.library,
            initial_dir=self.settings.last_browse_dir,
            custom_colors=self.settings.custom_colors,
        )
        self.workspace.folders_changed.connect(self._on_folders_changed)
        self.workspace.status_message.connect(self.show_toast)
        self.workspace.apply_requested.connect(self.apply_current_spec)
        self.workspace.restore_requested.connect(self.restore_selected_folders)
        self.workspace.save_preset_requested.connect(self.save_current_as_preset)
        self.workspace.undo_requested.connect(self.undo_last_action)
        self.workspace.redo_requested.connect(self.redo_last_action)
        self.workspace.custom_colors_changed.connect(self._on_custom_colors_changed)

        self.workspace.presets_panel.load_preset_requested.connect(self._load_preset_into_editor)
        self.workspace.presets_panel.apply_preset_requested.connect(self._apply_preset_to_selected)
        self.workspace.presets_panel.rename_preset_requested.connect(self._rename_preset)
        self.workspace.presets_panel.delete_preset_requested.connect(self._delete_preset)
        self.stack.addWidget(self.workspace)

        # Page 1: History
        self.history_page = HistoryPage(self.customizer.library)
        self.history_page.restore_folder_requested.connect(self._restore_single_from_history)
        self.history_page.relocate_folder_requested.connect(self._relocate_from_history)
        self.history_page.reedit_folder_requested.connect(self._reedit_from_history)
        self.history_page.remove_record_requested.connect(self._remove_from_history)
        self.history_page.refresh_requested.connect(self._refresh_history)
        self.stack.addWidget(self.history_page)

        # Page 2: Settings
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

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence.StandardKey.Undo, self).activated.connect(self.undo_last_action)
        QShortcut(QKeySequence.StandardKey.Redo, self).activated.connect(self.redo_last_action)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self).activated.connect(self.redo_last_action)
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(self.workspace.open_add_dialog)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.save_current_as_preset)

    def current_spec(self) -> CustomizationSpec:
        return self.workspace.current_spec()

    def load_spec_into_editor(self, spec: CustomizationSpec) -> None:
        self.workspace.load_spec(spec)

    def _on_folders_changed(self, _folders: list[Path]) -> None:
        self.settings.last_browse_dir = self.workspace.last_browse_dir()
        self.settings.save(self.paths.settings_path)

    def _on_custom_colors_changed(self, colors: list[str]) -> None:
        self.settings.custom_colors = colors
        self.settings.save(self.paths.settings_path)

    def apply_current_spec(self) -> None:
        folders = self.workspace.selected_folders()
        if not folders:
            self.show_toast("Drag or select at least one folder first.", is_error=True)
            return

        spec = self.current_spec()
        result = self.customizer.apply_to_folders(folders, spec)
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary, is_error=bool(result.failed and not result.succeeded))

        if result.failed:
            details = "\n".join(f"• {r.folder_path}: {r.message}" for r in result.failed[:5])
            QMessageBox.warning(self, "Some Folders Could Not Be Customized", details)

    def restore_selected_folders(self) -> None:
        folders = self.workspace.selected_folders()
        if not folders:
            self.show_toast("Drag or select at least one folder first.", is_error=True)
            return

        result = self.customizer.restore_folders(folders)
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary, is_error=bool(result.failed and not result.succeeded))

    def undo_last_action(self) -> None:
        if not self.customizer.undo_manager.can_undo():
            return
        result = self.customizer.undo()
        self._refresh_history()
        self._sync_undo_redo()
        self.show_toast(result.summary)

    def redo_last_action(self) -> None:
        if not self.customizer.undo_manager.can_redo():
            return
        result = self.customizer.redo()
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
        self.show_toast(f"Loaded preset '{preset.name}'.")

    def _apply_preset_to_selected(self, preset: PresetRecord) -> None:
        self.load_spec_into_editor(preset.spec)
        folders = self.workspace.selected_folders()
        if not folders:
            self.show_toast("Loaded preset. Drag folders to apply it.", is_error=False)
            return
        result = self.customizer.apply_to_folders(folders, preset.spec)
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
            self.workspace.add_folders([p])
        self.load_spec_into_editor(record.spec)
        self._switch_page("customize")
        self.sidebar.set_current_page("customize")
        self.show_toast(f"Loaded '{record.folder_name}' settings into editor.")

    def _remove_from_history(self, folder_path: str) -> None:
        self.customizer.history.delete_folder(folder_path)
        self._refresh_history()
        self.show_toast("Removed entry from history.")

    def _refresh_presets(self) -> None:
        self.workspace.presets_panel.set_presets(self.customizer.presets.list_presets())

    def _refresh_history(self) -> None:
        records = self.customizer.refresh_statuses()
        self.history_page.set_records(records)

    def _sync_undo_redo(self) -> None:
        self.workspace.set_undo_redo_state(
            self.customizer.undo_manager.can_undo(),
            self.customizer.undo_manager.can_redo(),
            self.customizer.undo_manager.undo_description(),
            self.customizer.undo_manager.redo_description(),
        )

    def _switch_page(self, page_key: str) -> None:
        mapping = {"customize": 0, "history": 1, "settings": 2}
        titles = {
            "customize": "Customize Folders",
            "history": "History",
            "settings": "Settings",
        }
        idx = mapping.get(page_key, 0)
        self._hero_heading.setText(titles.get(page_key, "Customize Folders"))
        if page_key == "history":
            self._refresh_history()
        elif page_key == "customize":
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
            self.workspace.set_theme_icon_color(tokens.text_primary)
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
                "QFrame#ToastBanner { border: 1px solid #C42B1C; border-radius: 6px; }"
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
            self.workspace.add_folders(dropped)
        else:
            event.ignore()
