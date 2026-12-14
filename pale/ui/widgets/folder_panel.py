"""Folder selection panel with draggable directory browser, quick jumps, and drop queue."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QDir, QFileInfo, QModelIndex, QSize, QStandardPaths, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent, QDropEvent, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFileIconProvider,
    QFileSystemModel,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTreeView,
    QVBoxLayout,
)

from pale.core.validators import validate_folder_target
from pale.ui.widgets.qt_image import pil_to_qpixmap
from pale.windows.icon_reader import inspect_folder_icon


class _DraggableFolderTree(QTreeView):
    """Directory tree that safely allows dragging folders as CopyAction URLs."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)

    def startDrag(self, supportedActions) -> None:
        # Force CopyAction so dragging a folder never moves the real folder on disk.
        super().startDrag(Qt.DropAction.CopyAction)


class _DropFolderListWidget(QListWidget):
    """Queue list accepting dragged folders from both Pale's tree and Windows Explorer."""

    folders_dropped = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)

    def _set_drag_highlight(self, active: bool) -> None:
        if active:
            self.setStyleSheet("QListWidget { border: 2px dashed #0067C0; border-radius: 8px; }")
        else:
            self.setStyleSheet("")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self._set_drag_highlight(True)
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drag_highlight(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_highlight(False)
        if not event.mimeData().hasUrls():
            event.ignore()
            return
        dropped = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if dropped:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.folders_dropped.emit(dropped)
        else:
            event.ignore()


class FolderPanel(QFrame):
    """Left column panel for browsing folders, dragging/dropping, and queuing targets."""

    folders_changed = Signal(list)
    status_message = Signal(str, bool)

    def __init__(self, initial_dir: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAcceptDrops(True)
        self._selected_paths: list[Path] = []
        self._last_browse_dir = initial_dir or str(Path.home())
        self._icon_provider = QFileIconProvider()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Folders")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()

        self._add_btn = QPushButton("+ Add Folder")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.clicked.connect(self.open_add_dialog)
        header.addWidget(self._add_btn)
        root.addLayout(header)

        # Quick jump pills
        jumps_row = QHBoxLayout()
        jumps_row.setSpacing(4)
        for label, std_loc in (
            ("Desktop", QStandardPaths.StandardLocation.DesktopLocation),
            ("Documents", QStandardPaths.StandardLocation.DocumentsLocation),
            ("Downloads", QStandardPaths.StandardLocation.DownloadLocation),
            ("Pictures", QStandardPaths.StandardLocation.PicturesLocation),
        ):
            loc_str = QStandardPaths.writableLocation(std_loc)
            if loc_str and Path(loc_str).exists():
                pill = QPushButton(label)
                pill.setObjectName("SegmentButton")
                pill.setCursor(Qt.CursorShape.PointingHandCursor)
                pill.clicked.connect(lambda _c=False, p=loc_str: self.navigate_browser(p))
                jumps_row.addWidget(pill)
        jumps_row.addStretch()
        root.addLayout(jumps_row)

        splitter = QSplitter(Qt.Orientation.Vertical)

        # Directory tree browser (draggable + double-clickable)
        browser_wrap = QFrame()
        browser_wrap.setObjectName("SubtleCard")
        bw_layout = QVBoxLayout(browser_wrap)
        bw_layout.setContentsMargins(6, 6, 6, 6)
        bw_layout.setSpacing(6)

        browser_top = QHBoxLayout()
        lbl_browse = QLabel("Browse Local Folders (drag or double-click to add)")
        lbl_browse.setObjectName("MutedText")
        browser_top.addWidget(lbl_browse)
        browser_top.addStretch()
        self._add_tree_btn = QPushButton("Add Selected")
        self._add_tree_btn.setObjectName("SegmentButton")
        self._add_tree_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_tree_btn.clicked.connect(self._add_from_tree_selection)
        browser_top.addWidget(self._add_tree_btn)
        bw_layout.addLayout(browser_top)

        self._fs_model = QFileSystemModel(self)
        self._fs_model.setFilter(QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot | QDir.Filter.Drives)
        self._fs_model.setRootPath("")

        self._tree = _DraggableFolderTree()
        self._tree.setModel(self._fs_model)
        self._tree.setHeaderHidden(True)
        for col in (1, 2, 3):
            self._tree.setColumnHidden(col, True)
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._tree.setAnimated(True)
        self._tree.setIndentation(16)
        self._tree.doubleClicked.connect(self._on_tree_double_clicked)
        bw_layout.addWidget(self._tree)

        if Path(self._last_browse_dir).exists():
            self.navigate_browser(self._last_browse_dir)

        splitter.addWidget(browser_wrap)

        # Selected folder queue + Drop zone
        queue_wrap = QFrame()
        queue_wrap.setObjectName("SubtleCard")
        qw_layout = QVBoxLayout(queue_wrap)
        qw_layout.setContentsMargins(6, 6, 6, 6)
        qw_layout.setSpacing(6)

        q_top = QHBoxLayout()
        self._queue_label = QLabel("Selected Folders (0)")
        self._queue_label.setObjectName("SectionTitle")
        q_top.addWidget(self._queue_label)
        q_top.addStretch()

        self._remove_btn = QPushButton("Remove")
        self._remove_btn.setObjectName("SegmentButton")
        self._remove_btn.setEnabled(False)
        self._remove_btn.clicked.connect(self.remove_selected_items)
        q_top.addWidget(self._remove_btn)

        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setObjectName("SegmentButton")
        self._clear_btn.setEnabled(False)
        self._clear_btn.clicked.connect(self.clear_folders)
        q_top.addWidget(self._clear_btn)
        qw_layout.addLayout(q_top)

        self._queue_list = _DropFolderListWidget()
        self._queue_list.setIconSize(QSize(28, 28))
        self._queue_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._queue_list.itemSelectionChanged.connect(self._update_buttons)
        self._queue_list.folders_dropped.connect(self.add_folders)
        qw_layout.addWidget(self._queue_list)

        drop_hint = QLabel("Drag folders here from above or Windows File Explorer")
        drop_hint.setObjectName("MutedText")
        drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qw_layout.addWidget(drop_hint)

        splitter.addWidget(queue_wrap)
        splitter.setSizes([250, 220])
        root.addWidget(splitter, 1)

    def navigate_browser(self, dir_path: str) -> None:
        idx = self._fs_model.index(dir_path)
        if idx.isValid():
            self._tree.setCurrentIndex(idx)
            self._tree.expand(idx)
            self._tree.scrollTo(idx)
            self._last_browse_dir = dir_path

    def last_browse_dir(self) -> str:
        return self._last_browse_dir

    def selected_folders(self) -> list[Path]:
        return list(self._selected_paths)

    def open_add_dialog(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select Folder to Customize",
            self._last_browse_dir,
        )
        if chosen:
            p = Path(chosen)
            self._last_browse_dir = str(p.parent if p.parent.exists() else p)
            self.add_folders([p])

    def add_folders(self, paths: list[Path]) -> int:
        added = 0
        rejected_reasons: list[str] = []
        existing_keys = {str(p.resolve()).lower() for p in self._selected_paths}

        for raw_path in paths:
            validation = validate_folder_target(raw_path)
            if not validation.valid:
                rejected_reasons.append(f"{raw_path.name or raw_path}: {validation.reason}")
                continue
            resolved = raw_path.resolve()
            key = str(resolved).lower()
            if key not in existing_keys:
                existing_keys.add(key)
                self._selected_paths.append(resolved)
                added += 1

        if added:
            self.refresh_queue_icons()
            self.folders_changed.emit(self.selected_folders())
            self.status_message.emit(
                f"Added {added} folder{'s' if added != 1 else ''}.",
                False,
            )
        elif rejected_reasons:
            self.status_message.emit(rejected_reasons[0], True)

        return added

    def set_folders(self, paths: list[Path]) -> None:
        self._selected_paths = []
        self.add_folders(paths)
        if not paths:
            self.refresh_queue_icons()
            self.folders_changed.emit([])

    def remove_selected_items(self) -> None:
        selected_rows = sorted(
            {self._queue_list.row(item) for item in self._queue_list.selectedItems()},
            reverse=True,
        )
        if not selected_rows:
            return
        for row in selected_rows:
            if 0 <= row < len(self._selected_paths):
                self._selected_paths.pop(row)
        self.refresh_queue_icons()
        self.folders_changed.emit(self.selected_folders())

    def clear_folders(self) -> None:
        if not self._selected_paths:
            return
        self._selected_paths.clear()
        self.refresh_queue_icons()
        self.folders_changed.emit([])

    def refresh_queue_icons(self) -> None:
        self._queue_list.clear()
        for folder in self._selected_paths:
            info = inspect_folder_icon(folder)
            qicon = self._resolve_qicon(folder, info.icon_path)
            badge = "  [Customized]" if info.has_custom_icon else ""
            item = QListWidgetItem(qicon, f"{folder.name}{badge}\n{folder}")
            item.setToolTip(str(folder))
            self._queue_list.addItem(item)
        self._queue_label.setText(f"Selected Folders ({len(self._selected_paths)})")
        self._update_buttons()

    def _resolve_qicon(self, folder: Path, icon_path: Path | None) -> QIcon:
        if icon_path and icon_path.exists():
            try:
                with Image.open(icon_path) as img:
                    sizes = img.info.get("sizes")
                    if sizes and hasattr(img, "ico"):
                        best_size = max(sizes, key=lambda s: s[0] * s[1])
                        frame = img.ico.getimage(best_size)
                        return QIcon(pil_to_qpixmap(frame.convert("RGBA")))
                    return QIcon(pil_to_qpixmap(img.convert("RGBA")))
            except Exception:
                pass
        return self._icon_provider.icon(QFileInfo(str(folder)))

    def _update_buttons(self) -> None:
        self._remove_btn.setEnabled(len(self._queue_list.selectedItems()) > 0)
        self._clear_btn.setEnabled(len(self._selected_paths) > 0)

    def _on_tree_double_clicked(self, index: QModelIndex) -> None:
        path_str = self._fs_model.filePath(index)
        if path_str:
            self.add_folders([Path(path_str)])

    def _add_from_tree_selection(self) -> None:
        indexes = self._tree.selectionModel().selectedRows()
        paths = [Path(self._fs_model.filePath(idx)) for idx in indexes if self._fs_model.filePath(idx)]
        if paths:
            self.add_folders(paths)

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
        dropped = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if dropped:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.add_folders(dropped)
        else:
            event.ignore()
