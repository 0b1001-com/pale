"""Right-side Presets Inspector panel opened from the bottom dock."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pale.core.models import PresetRecord
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap


class PresetsPanel(QFrame):
    """Saved presets inspector showing Apply and Delete (with confirmation) per preset."""

    apply_preset_requested = Signal(object)
    delete_preset_requested = Signal(int)

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._library = library

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(10)

        lbl = QLabel("Saved Presets")
        lbl.setObjectName("SectionTitle")
        root.addWidget(lbl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._container)
        root.addWidget(scroll, 1)

    def set_presets(self, presets: list[PresetRecord]) -> None:
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not presets:
            empty = QLabel("No saved presets yet.")
            empty.setObjectName("MutedText")
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._list_layout.addWidget(empty)
            return

        for preset in presets:
            self._list_layout.addWidget(self._build_row(preset))

    def _build_row(self, preset: PresetRecord) -> QFrame:
        card = QFrame()
        card.setObjectName("SubtleCard")
        outer = QVBoxLayout(card)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(10)
        thumb = QLabel()
        thumb.setFixedSize(38, 38)
        img = render_folder_image(preset.spec, size=96, library=self._library)
        thumb.setPixmap(scaled_pixmap(pil_to_qpixmap(img), 36))
        row.addWidget(thumb)

        info = QVBoxLayout()
        info.setSpacing(2)
        name_lbl = QLabel(preset.name)
        name_lbl.setObjectName("SectionTitle")
        info.addWidget(name_lbl)

        meta = QLabel(f"{preset.spec.color_hex} • {preset.spec.folder_style}")
        meta.setObjectName("MutedText")
        info.addWidget(meta)
        row.addLayout(info, 1)
        outer.addLayout(row)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("PrimaryButton")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.clicked.connect(lambda _c=False, p=preset: self.apply_preset_requested.emit(p))
        btns.addWidget(apply_btn, 1)

        delete_btn = QPushButton("Delete")
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.clicked.connect(lambda _c=False, p=preset: self._confirm_delete(p))
        btns.addWidget(delete_btn, 1)
        outer.addLayout(btns)

        return card

    def _confirm_delete(self, preset: PresetRecord) -> None:
        answer = QMessageBox.question(
            self,
            "Delete Preset",
            f"Are you sure you want to delete preset '{preset.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.delete_preset_requested.emit(preset.id)
