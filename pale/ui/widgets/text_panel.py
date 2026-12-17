"""Text Inspector panel: Text on folder, royalty-free fonts, size slider, X/Y offsets, and ColorPickerDialog."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from pale.ui.fonts import load_bundled_fonts
from pale.ui.widgets.color_panel import ColorPickerDialog


class TextPanel(QFrame):
    """Controls for folder overlay text: content, OFL font, size slider, X/Y offsets, color, remove."""

    text_changed = Signal()
    remove_text_requested = Signal()
    custom_colors_updated = Signal(list)

    def __init__(
        self,
        custom_colors_provider: Callable[[], list[str]] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._syncing = False
        self._text_color_hex: str | None = None
        self._custom_colors_provider = custom_colors_provider

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(10)

        # 1. Text on folder
        txt_lbl = QLabel("Text on folder")
        txt_lbl.setObjectName("MutedText")
        root.addWidget(txt_lbl)

        self._text_input = QLineEdit()
        self._text_input.setPlaceholderText("edit text")
        self._text_input.textChanged.connect(self._emit_changed)
        root.addWidget(self._text_input)

        # 2. Font label + royalty-free Google Fonts selector
        font_lbl = QLabel("Font")
        font_lbl.setObjectName("MutedText")
        root.addWidget(font_lbl)

        self._font_combo = QComboBox()
        self._font_combo.setStyleSheet("QComboBox { combobox-popup: 0; }")
        self._font_combo.setMaxVisibleItems(5)
        self._font_combo.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._font_combo.view().setMaximumHeight(160)
        for fam in load_bundled_fonts():
            self._font_combo.addItem(fam, fam)
        idx_arch = self._font_combo.findData("Archivo")
        if idx_arch >= 0:
            self._font_combo.setCurrentIndex(idx_arch)
        self._font_combo.currentIndexChanged.connect(self._emit_changed)
        root.addWidget(self._font_combo)

        # 3. Font Size label + Slider ONLY (no number)
        size_lbl = QLabel("Font Size")
        size_lbl.setObjectName("MutedText")
        root.addWidget(size_lbl)

        self._size_slider = QSlider(Qt.Orientation.Horizontal)
        self._size_slider.setRange(8, 48)
        self._size_slider.setValue(16)
        self._size_slider.valueChanged.connect(self._emit_changed)
        root.addWidget(self._size_slider)

        # 4. Position X & Y offsets (reflect immediately)
        ox_lbl = QLabel("Position X")
        ox_lbl.setObjectName("MutedText")
        root.addWidget(ox_lbl)

        self._ox_slider = QSlider(Qt.Orientation.Horizontal)
        self._ox_slider.setRange(-35, 35)
        self._ox_slider.setValue(0)
        self._ox_slider.valueChanged.connect(self._emit_changed)
        root.addWidget(self._ox_slider)

        oy_lbl = QLabel("Position Y")
        oy_lbl.setObjectName("MutedText")
        root.addWidget(oy_lbl)

        self._oy_slider = QSlider(Qt.Orientation.Horizontal)
        self._oy_slider.setRange(-35, 35)
        self._oy_slider.setValue(0)
        self._oy_slider.valueChanged.connect(self._emit_changed)
        root.addWidget(self._oy_slider)

        # 5. Bold + Text Color (reusing draggable ColorPickerDialog for Custom Color)
        style_row = QHBoxLayout()
        style_row.setSpacing(8)
        self._bold_btn = QPushButton("Bold")
        self._bold_btn.setObjectName("SegmentButton")
        self._bold_btn.setCheckable(True)
        self._bold_btn.clicked.connect(self._emit_changed)
        style_row.addWidget(self._bold_btn)

        self._color_combo = QComboBox()
        self._color_combo.addItem("Auto Contrast", "auto")
        self._color_combo.addItem("Black", "#1E242B")
        self._color_combo.addItem("White", "#FFFFFF")
        self._color_combo.addItem("Custom Color...", "custom")
        self._color_combo.activated.connect(self._on_color_activated)
        style_row.addWidget(self._color_combo, 1)
        root.addLayout(style_row)

        root.addStretch()

        # 6. Remove Text at the bottom
        self._remove_btn = QPushButton("Remove Text")
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.clicked.connect(self._on_remove_clicked)
        root.addWidget(self._remove_btn)

    def _emit_changed(self, *_args) -> None:
        if not self._syncing:
            self.text_changed.emit()

    def _on_color_activated(self, index: int) -> None:
        if self._syncing:
            return
        data = self._color_combo.itemData(index)
        if data == "auto":
            self._text_color_hex = None
        elif data == "custom":
            custom_palette = self._custom_colors_provider() if self._custom_colors_provider else None
            dlg = ColorPickerDialog(
                initial_color=self._text_color_hex or "#1E242B",
                custom_colors=custom_palette,
                title="Custom Text Color",
                parent=self,
            )
            if dlg.exec() == ColorPickerDialog.DialogCode.Accepted:
                self._text_color_hex = dlg.selected_color()
                self.custom_colors_updated.emit(dlg.custom_colors())
            else:
                self._sync_color_combo_selection()
                return
        else:
            self._text_color_hex = str(data)
        self.text_changed.emit()

    def _sync_color_combo_selection(self) -> None:
        self._syncing = True
        try:
            if self._text_color_hex is None:
                self._color_combo.setCurrentIndex(0)
            else:
                idx = self._color_combo.findData(self._text_color_hex.upper())
                self._color_combo.setCurrentIndex(idx if idx >= 0 else 3)
        finally:
            self._syncing = False

    def _on_remove_clicked(self) -> None:
        self.clear_text(emit=False)
        self.remove_text_requested.emit()

    def clear_text(self, emit: bool = True) -> None:
        self._syncing = True
        try:
            self._text_input.setText("")
            self._ox_slider.setValue(0)
            self._oy_slider.setValue(0)
        finally:
            self._syncing = False
        if emit:
            self.text_changed.emit()

    def set_text_content(self, text: str, emit: bool = True) -> None:
        self._syncing = True
        try:
            if self._text_input.text() != text:
                self._text_input.setText(text)
        finally:
            self._syncing = False
        if emit:
            self.text_changed.emit()

    def values(self) -> dict:
        fam = self._font_combo.currentData() or self._font_combo.currentText() or "Archivo"
        return {
            "text_content": self._text_input.text(),
            "text_font": str(fam),
            "text_size": self._size_slider.value(),
            "text_color_hex": self._text_color_hex,
            "text_bold": self._bold_btn.isChecked(),
            "text_offset_x": self._ox_slider.value(),
            "text_offset_y": self._oy_slider.value(),
        }

    def load_values(
        self,
        text_content: str,
        text_font: str,
        text_size: int,
        text_color_hex: str | None,
        text_bold: bool,
        text_offset_x: int = 0,
        text_offset_y: int = 0,
    ) -> None:
        self._syncing = True
        try:
            self._text_input.setText(text_content)
            idx_font = self._font_combo.findData(text_font)
            if idx_font < 0:
                idx_font = self._font_combo.findText(text_font)
            if idx_font >= 0:
                self._font_combo.setCurrentIndex(idx_font)
            self._size_slider.setValue(max(8, min(48, text_size)))
            self._bold_btn.setChecked(text_bold)
            self._ox_slider.setValue(max(-35, min(35, text_offset_x)))
            self._oy_slider.setValue(max(-35, min(35, text_offset_y)))
            self._text_color_hex = text_color_hex
        finally:
            self._syncing = False
        self._sync_color_combo_selection()
