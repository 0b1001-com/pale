"""Right-side Presets Inspector panel opened from the bottom dock."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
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


class PresetsPanel(QFrame):
    """Compact saved presets inspector for loading, applying, renaming, and deleting."""

    load_preset_requested = Signal(object)
    apply_preset_requested = Signal(object)
    rename_preset_requested = Signal(int, str)
    delete_preset_requested = Signal(int)
    save_current_requested = Signal()

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._library = library

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        lbl = QLabel("Saved Presets")
        lbl.setObjectName("SectionTitle")
        top.addWidget(lbl)
        top.addStretch()

        save_btn = QPushButton("+ Save")
        save_btn.setObjectName("SegmentButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self.save_current_requested.emit)
        top.addWidget(save_btn)
        root.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(6)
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
            empty = QLabel("No saved presets yet.\nClick [ save as preset ] below the preview.")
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
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(8)
        thumb = QLabel()
        thumb.setFixedSize(36, 36)
        img = render_folder_image(preset.spec, size=96, library=self._library)
        thumb.setPixmap(scaled_pixmap(pil_to_qpixmap(img), 34))
        row.addWidget(thumb)

        info = QVBoxLayout()
        info.setSpacing(1)
        name_lbl = QLabel(preset.name)
        name_lbl.setObjectName("SectionTitle")
        info.addWidget(name_lbl)

        meta = QLabel(f"{preset.spec.color_hex} • {preset.spec.folder_style}")
        meta.setObjectName("MutedText")
        info.addWidget(meta)
        row.addLayout(info, 1)
        outer.addLayout(row)

        btns = QHBoxLayout()
        btns.setSpacing(4)
        load_btn = QPushButton("Load")
        load_btn.setObjectName("SegmentButton")
        load_btn.clicked.connect(lambda _c=False, p=preset: self.load_preset_requested.emit(p))
        btns.addWidget(load_btn)

        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("PrimaryButton")
        apply_btn.clicked.connect(lambda _c=False, p=preset: self.apply_preset_requested.emit(p))
        btns.addWidget(apply_btn)

        ren_btn = QPushButton("Rename")
        ren_btn.setObjectName("SegmentButton")
        ren_btn.clicked.connect(lambda _c=False, p=preset: self._prompt_rename(p))
        btns.addWidget(ren_btn)

        del_btn = QPushButton("×")
        del_btn.setObjectName("SegmentButton")
        del_btn.setFixedWidth(26)
        del_btn.setToolTip("Delete preset")
        del_btn.clicked.connect(lambda _c=False, pid=preset.id: self.delete_preset_requested.emit(pid))
        btns.addWidget(del_btn)
        outer.addLayout(btns)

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
