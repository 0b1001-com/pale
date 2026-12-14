"""Saved customization presets grid page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pale.core.models import PresetRecord
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap


class PresetsPage(QWidget):
    """Displays saved presets with live previews and Load / Apply / Rename / Delete actions."""

    load_preset_requested = Signal(object)
    apply_preset_requested = Signal(object)
    rename_preset_requested = Signal(int, str)
    delete_preset_requested = Signal(int)

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self._library = library

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Saved Presets")
        title.setObjectName("PageTitle")
        header.addWidget(title)
        header.addStretch()
        subtitle = QLabel("Reuse your favorite folder colors and icon styles across any folder.")
        subtitle.setObjectName("MutedText")
        header.addWidget(subtitle)
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._grid = QGridLayout(self._container)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(12)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(self._container)
        root.addWidget(scroll, 1)

    def set_presets(self, presets: list[PresetRecord]) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not presets:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 32, 24, 32)
            lbl = QLabel("No saved presets yet.\nDesign a folder on the Customize tab and click 'Save as Preset...'.")
            lbl.setObjectName("MutedText")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(lbl)
            self._grid.addWidget(empty, 0, 0)
            return

        cols = 3
        for idx, preset in enumerate(presets):
            card = self._build_card(preset)
            self._grid.addWidget(card, idx // cols, idx % cols)

    def _build_card(self, preset: PresetRecord) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(250)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        thumb = QLabel()
        thumb.setFixedSize(72, 72)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img = render_folder_image(preset.spec, size=128, library=self._library)
        thumb.setPixmap(scaled_pixmap(pil_to_qpixmap(img), 68))
        layout.addWidget(thumb, alignment=Qt.AlignmentFlag.AlignCenter)

        name_lbl = QLabel(preset.name)
        name_lbl.setObjectName("SectionTitle")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(name_lbl)

        meta_lbl = QLabel(f"{preset.spec.color_hex} • {preset.spec.mode.value.replace('_', ' ').title()}")
        meta_lbl.setObjectName("MutedText")
        meta_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(meta_lbl)

        btn_row1 = QHBoxLayout()
        load_btn = QPushButton("Load")
        load_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        load_btn.clicked.connect(lambda _c=False, p=preset: self.load_preset_requested.emit(p))
        btn_row1.addWidget(load_btn)

        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("PrimaryButton")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.clicked.connect(lambda _c=False, p=preset: self.apply_preset_requested.emit(p))
        btn_row1.addWidget(apply_btn)
        layout.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        rename_btn = QPushButton("Rename")
        rename_btn.setObjectName("SegmentButton")
        rename_btn.clicked.connect(lambda _c=False, p=preset: self._prompt_rename(p))
        btn_row2.addWidget(rename_btn)

        del_btn = QPushButton("Delete")
        del_btn.setObjectName("SegmentButton")
        del_btn.clicked.connect(lambda _c=False, pid=preset.id: self.delete_preset_requested.emit(pid))
        btn_row2.addWidget(del_btn)
        layout.addLayout(btn_row2)

        return card

    def _prompt_rename(self, preset: PresetRecord) -> None:
        new_name, ok = QInputDialog.getText(
            self,
            "Rename Preset",
            "New preset name:",
            text=preset.name,
        )
        if ok and new_name.strip():
            self.rename_preset_requested.emit(preset.id, new_name.strip())
