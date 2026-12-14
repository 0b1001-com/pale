"""Recent customizations and managed folder history page."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pale.core.models import FolderStatus, HistoryRecord
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap


class HistoryPage(QWidget):
    """Displays customized folders, status pills, and Restore / Relocate / Re-edit actions."""

    restore_folder_requested = Signal(str)
    relocate_folder_requested = Signal(str, str)
    reedit_folder_requested = Signal(object)
    remove_record_requested = Signal(str)
    refresh_requested = Signal()

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self._library = library

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Recent Customizations")
        title.setObjectName("PageTitle")
        header.addWidget(title)
        header.addStretch()

        self._refresh_btn = QPushButton("Check Folder Statuses")
        self._refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        header.addWidget(self._refresh_btn)
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._list_container)
        root.addWidget(scroll, 1)

    def set_records(self, records: list[HistoryRecord]) -> None:
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not records:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 32, 24, 32)
            lbl = QLabel("No folder customizations recorded yet.")
            lbl.setObjectName("MutedText")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(lbl)
            self._list_layout.addWidget(empty)
            return

        for rec in records:
            self._list_layout.addWidget(self._build_row(rec))

    def _build_row(self, rec: HistoryRecord) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(12)

        thumb = QLabel()
        thumb.setFixedSize(44, 44)
        img = render_folder_image(rec.spec, size=96, library=self._library)
        thumb.setPixmap(scaled_pixmap(pil_to_qpixmap(img), 40))
        row.addWidget(thumb)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name_lbl = QLabel(rec.folder_name)
        name_lbl.setObjectName("SectionTitle")
        info_col.addWidget(name_lbl)

        path_lbl = QLabel(rec.folder_path)
        path_lbl.setObjectName("MutedText")
        info_col.addWidget(path_lbl)

        ts_lbl = QLabel(f"Updated: {rec.updated_at}  •  {rec.spec.color_hex}")
        ts_lbl.setObjectName("MutedText")
        info_col.addWidget(ts_lbl)
        row.addLayout(info_col, 1)

        pill = QLabel(rec.status.value.capitalize())
        if rec.status == FolderStatus.ACTIVE:
            pill.setObjectName("StatusPillActive")
        elif rec.status == FolderStatus.MISSING:
            pill.setObjectName("StatusPillMissing")
        else:
            pill.setObjectName("StatusPillRestored")
        row.addWidget(pill)

        if rec.status == FolderStatus.MISSING:
            relocate_btn = QPushButton("Relocate...")
            relocate_btn.clicked.connect(lambda _c=False, old=rec.folder_path: self._prompt_relocate(old))
            row.addWidget(relocate_btn)
        else:
            open_btn = QPushButton("Open")
            open_btn.setObjectName("SegmentButton")
            open_btn.clicked.connect(
                lambda _c=False, p=rec.folder_path: QDesktopServices.openUrl(QUrl.fromLocalFile(p))
            )
            row.addWidget(open_btn)

            edit_btn = QPushButton("Re-edit")
            edit_btn.setObjectName("SegmentButton")
            edit_btn.clicked.connect(lambda _c=False, r=rec: self.reedit_folder_requested.emit(r))
            row.addWidget(edit_btn)

            if rec.status == FolderStatus.ACTIVE:
                restore_btn = QPushButton("Restore")
                restore_btn.clicked.connect(
                    lambda _c=False, p=rec.folder_path: self.restore_folder_requested.emit(p)
                )
                row.addWidget(restore_btn)

        remove_btn = QPushButton("Remove")
        remove_btn.setObjectName("SegmentButton")
        remove_btn.setToolTip("Remove this entry from history list")
        remove_btn.clicked.connect(
            lambda _c=False, p=rec.folder_path: self.remove_record_requested.emit(p)
        )
        row.addWidget(remove_btn)

        return card

    def _prompt_relocate(self, old_path: str) -> None:
        start_dir = str(Path(old_path).parent) if Path(old_path).parent.exists() else str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Locate Moved or Renamed Folder", start_dir)
        if chosen:
            self.relocate_folder_requested.emit(old_path, chosen)
