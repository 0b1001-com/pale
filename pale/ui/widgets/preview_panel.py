"""Real-time folder preview panel with Explorer-scale thumbnails and action buttons."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from pale.core.models import CustomizationSpec
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap


class PreviewPanel(QFrame):
    """Right column panel displaying live preview and Apply / Restore / Preset / Undo / Redo actions."""

    apply_requested = Signal()
    restore_requested = Signal()
    save_preset_requested = Signal()
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._library = library
        self._spec = CustomizationSpec()
        self._dark_stage = False

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(35)
        self._debounce.timeout.connect(self._render_now)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        top_row = QHBoxLayout()
        title = QLabel("Live Preview")
        title.setObjectName("SectionTitle")
        top_row.addWidget(title)
        top_row.addStretch()

        self._bg_toggle = QPushButton("Dark Backdrop")
        self._bg_toggle.setObjectName("SegmentButton")
        self._bg_toggle.setCheckable(True)
        self._bg_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._bg_toggle.clicked.connect(self._toggle_stage_backdrop)
        top_row.addWidget(self._bg_toggle)
        root.addLayout(top_row)

        # Stage card showing 128px main preview + 48px and 24px Explorer scales
        self._stage = QFrame()
        self._stage.setObjectName("SubtleCard")
        stage_layout = QVBoxLayout(self._stage)
        stage_layout.setContentsMargins(16, 20, 16, 16)
        stage_layout.setSpacing(12)

        self._preview_large = QLabel()
        self._preview_large.setFixedSize(144, 144)
        self._preview_large.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stage_layout.addWidget(self._preview_large, alignment=Qt.AlignmentFlag.AlignCenter)

        self._folder_caption = QLabel("No folder selected")
        self._folder_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._folder_caption.setWordWrap(True)
        stage_layout.addWidget(self._folder_caption)

        scales_row = QHBoxLayout()
        scales_row.setSpacing(16)
        scales_row.addStretch()

        med_col = QVBoxLayout()
        self._preview_48 = QLabel()
        self._preview_48.setFixedSize(48, 48)
        self._preview_48.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl48 = QLabel("48px")
        lbl48.setObjectName("MutedText")
        lbl48.setAlignment(Qt.AlignmentFlag.AlignCenter)
        med_col.addWidget(self._preview_48, alignment=Qt.AlignmentFlag.AlignCenter)
        med_col.addWidget(lbl48)
        scales_row.addLayout(med_col)

        sm_col = QVBoxLayout()
        self._preview_24 = QLabel()
        self._preview_24.setFixedSize(24, 24)
        self._preview_24.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl24 = QLabel("24px")
        lbl24.setObjectName("MutedText")
        lbl24.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sm_col.addWidget(self._preview_24, alignment=Qt.AlignmentFlag.AlignCenter)
        sm_col.addWidget(lbl24)
        scales_row.addLayout(sm_col)

        scales_row.addStretch()
        stage_layout.addLayout(scales_row)
        root.addWidget(self._stage)

        self._target_detail = QLabel("Select or drop one or more folders to begin.")
        self._target_detail.setObjectName("MutedText")
        self._target_detail.setWordWrap(True)
        root.addWidget(self._target_detail)

        root.addStretch()

        # Primary Apply & Restore actions
        self._apply_btn = QPushButton("Apply to Folder")
        self._apply_btn.setObjectName("PrimaryButton")
        self._apply_btn.setMinimumHeight(36)
        self._apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_btn.setEnabled(False)
        self._apply_btn.clicked.connect(self.apply_requested.emit)
        root.addWidget(self._apply_btn)

        self._restore_btn = QPushButton("Restore Original Icon")
        self._restore_btn.setMinimumHeight(34)
        self._restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._restore_btn.setEnabled(False)
        self._restore_btn.clicked.connect(self.restore_requested.emit)
        root.addWidget(self._restore_btn)

        self._save_preset_btn = QPushButton("Save as Preset...")
        self._save_preset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_preset_btn.clicked.connect(self.save_preset_requested.emit)
        root.addWidget(self._save_preset_btn)

        undo_row = QHBoxLayout()
        undo_row.setSpacing(6)
        self._undo_btn = QPushButton("Undo")
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self.undo_requested.emit)
        undo_row.addWidget(self._undo_btn)

        self._redo_btn = QPushButton("Redo")
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self.redo_requested.emit)
        undo_row.addWidget(self._redo_btn)
        root.addLayout(undo_row)

        self._render_now()

    def update_spec(self, spec: CustomizationSpec) -> None:
        self._spec = spec
        self._debounce.start()

    def render_immediately(self, spec: CustomizationSpec) -> None:
        self._spec = spec
        self._debounce.stop()
        self._render_now()

    def set_selected_folders(self, folders: list[Path]) -> None:
        count = len(folders)
        has_any = count > 0
        self._apply_btn.setEnabled(has_any)
        self._restore_btn.setEnabled(has_any)

        if count == 0:
            self._folder_caption.setText("Preview Folder")
            self._target_detail.setText("Select or drop one or more folders to begin.")
            self._apply_btn.setText("Apply to Folder")
            self._restore_btn.setText("Restore Original Icon")
        elif count == 1:
            f = folders[0]
            self._folder_caption.setText(f.name)
            self._target_detail.setText(f"Location: {f}")
            self._apply_btn.setText("Apply to Folder")
            self._restore_btn.setText("Restore Original Icon")
        else:
            self._folder_caption.setText(f"{count} Folders Selected")
            names = ", ".join(p.name for p in folders[:4])
            if count > 4:
                names += f", +{count - 4} more"
            self._target_detail.setText(f"Batch target: {names}")
            self._apply_btn.setText(f"Apply to {count} Folders")
            self._restore_btn.setText(f"Restore {count} Folders")

    def set_undo_redo_state(
        self,
        can_undo: bool,
        can_redo: bool,
        undo_desc: str = "",
        redo_desc: str = "",
    ) -> None:
        self._undo_btn.setEnabled(can_undo)
        self._redo_btn.setEnabled(can_redo)
        self._undo_btn.setToolTip(f"Undo: {undo_desc}" if can_undo and undo_desc else "Nothing to undo")
        self._redo_btn.setToolTip(f"Redo: {redo_desc}" if can_redo and redo_desc else "Nothing to redo")

    def _toggle_stage_backdrop(self) -> None:
        self._dark_stage = self._bg_toggle.isChecked()
        if self._dark_stage:
            self._stage.setStyleSheet(
                "QFrame#SubtleCard { background-color: #1F1F1F; border: 1px solid #3C3C3C; border-radius: 8px; }"
                "QLabel { color: #F2F2F2; }"
            )
            self._bg_toggle.setText("Light Backdrop")
        else:
            self._stage.setStyleSheet("")
            self._bg_toggle.setText("Dark Backdrop")

    def _render_now(self) -> None:
        img = render_folder_image(self._spec, size=256, library=self._library)
        pixmap = pil_to_qpixmap(img)
        self._preview_large.setPixmap(scaled_pixmap(pixmap, 136))
        self._preview_48.setPixmap(scaled_pixmap(pixmap, 48))
        self._preview_24.setPixmap(scaled_pixmap(pixmap, 24))
