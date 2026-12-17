"""Text Inspector panel matching Screenshot 3 (font family, size, text, color, remove)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QFontComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

TEXT_SIZE_OPTIONS: list[int] = [8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48]


class TextPanel(QFrame):
    """Controls for folder overlay text: font family, size, text input, color, and Remove Text."""

    text_changed = Signal()
    remove_text_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._syncing = False
        self._text_color_hex: str | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Font selector dropdown (Arial by default, matching mockup)
        self._font_combo = QFontComboBox()
        self._font_combo.setCurrentFont(QFont("Arial"))
        self._font_combo.currentFontChanged.connect(self._emit_changed)
        root.addWidget(self._font_combo)

        # Size row ("Size [ 16 v ]")
        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        size_lbl = QLabel("Size")
        size_lbl.setObjectName("MutedText")
        size_row.addWidget(size_lbl)
        size_row.addStretch()

        self._size_combo = QComboBox()
        self._size_combo.setEditable(True)
        for sz in TEXT_SIZE_OPTIONS:
            self._size_combo.addItem(str(sz), sz)
        self._size_combo.setCurrentText("16")
        self._size_combo.setFixedWidth(74)
        self._size_combo.currentTextChanged.connect(self._on_size_combo_changed)
        size_row.addWidget(self._size_combo)
        root.addLayout(size_row)

        # Smooth size slider
        self._size_slider = QSlider(Qt.Orientation.Horizontal)
        self._size_slider.setRange(8, 48)
        self._size_slider.setValue(16)
        self._size_slider.valueChanged.connect(self._on_size_slider_changed)
        root.addWidget(self._size_slider)

        # Text input field (synced with inline preview overlay)
        txt_lbl = QLabel("Text on folder")
        txt_lbl.setObjectName("MutedText")
        root.addWidget(txt_lbl)

        self._text_input = QLineEdit()
        self._text_input.setPlaceholderText("edit text")
        self._text_input.textChanged.connect(self._emit_changed)
        root.addWidget(self._text_input)

        # Bold + Text Color row
        style_row = QHBoxLayout()
        style_row.setSpacing(6)
        self._bold_btn = QPushButton("Bold")
        self._bold_btn.setObjectName("SegmentButton")
        self._bold_btn.setCheckable(True)
        self._bold_btn.clicked.connect(self._emit_changed)
        style_row.addWidget(self._bold_btn)

        self._color_combo = QComboBox()
        self._color_combo.addItem("Auto Contrast", "auto")
        self._color_combo.addItem("Dark Ink", "#1E242B")
        self._color_combo.addItem("White", "#FFFFFF")
        self._color_combo.addItem("Custom...", "custom")
        self._color_combo.currentIndexChanged.connect(self._on_color_combo_changed)
        style_row.addWidget(self._color_combo, 1)
        root.addLayout(style_row)

        # Offset Y slider for quick vertical alignment
        oy_row = QHBoxLayout()
        oy_lbl = QLabel("Vertical Offset")
        oy_lbl.setObjectName("MutedText")
        oy_row.addWidget(oy_lbl)
        self._oy_slider = QSlider(Qt.Orientation.Horizontal)
        self._oy_slider.setRange(-25, 25)
        self._oy_slider.setValue(0)
        self._oy_slider.valueChanged.connect(self._emit_changed)
        oy_row.addWidget(self._oy_slider, 1)
        root.addLayout(oy_row)

        root.addStretch()

        self._remove_btn = QPushButton("Remove Text")
        self._remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_btn.clicked.connect(self._on_remove_clicked)
        root.addWidget(self._remove_btn)

    def _emit_changed(self, *_args) -> None:
        if not self._syncing:
            self.text_changed.emit()

    def _on_size_combo_changed(self, text: str) -> None:
        if self._syncing:
            return
        try:
            val = max(8, min(72, int(text.strip())))
        except ValueError:
            return
        self._syncing = True
        try:
            self._size_slider.setValue(min(48, val))
        finally:
            self._syncing = False
        self.text_changed.emit()

    def _on_size_slider_changed(self, val: int) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            self._size_combo.setCurrentText(str(val))
        finally:
            self._syncing = False
        self.text_changed.emit()

    def _on_color_combo_changed(self) -> None:
        if self._syncing:
            return
        data = self._color_combo.currentData()
        if data == "auto":
            self._text_color_hex = None
        elif data == "custom":
            chosen = QColorDialog.getColor(
                QColor(self._text_color_hex or "#1E242B"),
                self,
                "Select Text Color",
            )
            if chosen.isValid():
                self._text_color_hex = chosen.name().upper()
            else:
                self._syncing = True
                self._color_combo.setCurrentIndex(0)
                self._syncing = False
                self._text_color_hex = None
        else:
            self._text_color_hex = str(data)
        self.text_changed.emit()

    def _on_remove_clicked(self) -> None:
        self.clear_text(emit=False)
        self.remove_text_requested.emit()

    def clear_text(self, emit: bool = True) -> None:
        self._syncing = True
        try:
            self._text_input.setText("")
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
        try:
            size_val = max(8, min(72, int(self._size_combo.currentText().strip())))
        except ValueError:
            size_val = self._size_slider.value()
        return {
            "text_content": self._text_input.text(),
            "text_font": self._font_combo.currentFont().family() or "Arial",
            "text_size": size_val,
            "text_color_hex": self._text_color_hex,
            "text_bold": self._bold_btn.isChecked(),
            "text_offset_x": 0,
            "text_offset_y": self._oy_slider.value(),
        }

    def load_values(
        self,
        text_content: str,
        text_font: str,
        text_size: int,
        text_color_hex: str | None,
        text_bold: bool,
        text_offset_y: int,
    ) -> None:
        self._syncing = True
        try:
            self._text_input.setText(text_content)
            self._font_combo.setCurrentFont(QFont(text_font or "Arial"))
            self._size_combo.setCurrentText(str(text_size))
            self._size_slider.setValue(max(8, min(48, text_size)))
            self._bold_btn.setChecked(text_bold)
            self._oy_slider.setValue(max(-25, min(25, text_offset_y)))
            self._text_color_hex = text_color_hex
            if text_color_hex is None:
                self._color_combo.setCurrentIndex(0)
            else:
                idx = self._color_combo.findData(text_color_hex.upper())
                if idx >= 0:
                    self._color_combo.setCurrentIndex(idx)
                else:
                    self._color_combo.setCurrentIndex(3)
        finally:
            self._syncing = False
