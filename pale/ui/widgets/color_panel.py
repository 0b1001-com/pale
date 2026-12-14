"""Interactive HSV color wheel with Brightness slider and synchronized HEX / RGB controls."""

from __future__ import annotations

import colorsys
import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QColorDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from pale.config.palettes import (
    DEFAULT_FOLDER_COLOR,
    hex_to_rgb,
    normalize_hex,
    rgb_to_hex,
)


class ColorWheelWidget(QWidget):
    """Circular HSV color wheel widget for continuous Hue and Saturation selection."""

    hsv_changed = Signal(float, float)

    def __init__(self, diameter: int = 160, parent=None) -> None:
        super().__init__(parent)
        self._diameter = diameter
        self._hue = 0.11  # 0..1
        self._sat = 0.74  # 0..1
        self._val = 0.95  # 0..1
        self._cached_key: tuple[int, int] | None = None
        self._cached_image: QImage | None = None
        self.setFixedSize(diameter, diameter)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_hsv(self, hue: float, sat: float, val: float) -> None:
        self._hue = hue % 1.0
        self._sat = max(0.0, min(1.0, sat))
        self._val = max(0.0, min(1.0, val))
        self.update()

    def set_value(self, val: float) -> None:
        self._val = max(0.0, min(1.0, val))
        self.update()

    def _ensure_wheel_image(self) -> QImage:
        d = self._diameter
        val_bucket = int(round(self._val * 100))
        key = (d, val_bucket)
        if self._cached_key == key and self._cached_image is not None:
            return self._cached_image

        radius = (d - 4) / 2.0
        cx = (d - 1) / 2.0
        cy = (d - 1) / 2.0
        v = val_bucket / 100.0
        buf = bytearray(d * d * 4)

        idx = 0
        for y in range(d):
            dy = y - cy
            for x in range(d):
                dx = x - cx
                dist = math.hypot(dx, dy)
                if dist <= radius + 1.0:
                    sat = min(1.0, dist / radius) if radius > 0 else 0.0
                    angle = math.atan2(-dy, dx)
                    hue = (angle / (2.0 * math.pi)) % 1.0
                    rf, gf, bf = colorsys.hsv_to_rgb(hue, sat, v)
                    alpha = 255
                    if dist > radius - 1.0:
                        alpha = max(0, min(255, int(round((radius + 1.0 - dist) * 127.5))))
                    buf[idx] = int(round(rf * 255))
                    buf[idx + 1] = int(round(gf * 255))
                    buf[idx + 2] = int(round(bf * 255))
                    buf[idx + 3] = alpha
                idx += 4

        img = QImage(bytes(buf), d, d, d * 4, QImage.Format.Format_RGBA8888).copy()
        self._cached_key = key
        self._cached_image = img
        return img

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        wheel = self._ensure_wheel_image()
        painter.drawImage(0, 0, wheel)

        # Subtle outer ring border
        radius = (self._diameter - 4) / 2.0
        cx = (self._diameter - 1) / 2.0
        cy = (self._diameter - 1) / 2.0
        painter.setPen(QPen(QColor(128, 128, 128, 95), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # Selector handle at (hue, sat)
        angle = self._hue * 2.0 * math.pi
        px = cx + math.cos(angle) * self._sat * radius
        py = cy - math.sin(angle) * self._sat * radius

        rf, gf, bf = colorsys.hsv_to_rgb(self._hue, self._sat, self._val)
        sel_color = QColor(int(round(rf * 255)), int(round(gf * 255)), int(round(bf * 255)))

        painter.setPen(QPen(QColor("#FFFFFF"), 2.4))
        painter.setBrush(sel_color)
        painter.drawEllipse(QPointF(px, py), 6.5, 6.5)
        painter.setPen(QPen(QColor(30, 30, 30, 170), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(px, py), 7.5, 7.5)

    def _pick_at(self, pos: QPointF) -> None:
        radius = (self._diameter - 4) / 2.0
        cx = (self._diameter - 1) / 2.0
        cy = (self._diameter - 1) / 2.0
        dx = pos.x() - cx
        dy = pos.y() - cy
        dist = math.hypot(dx, dy)
        sat = min(1.0, dist / radius) if radius > 0 else 0.0
        hue = (math.atan2(-dy, dx) / (2.0 * math.pi)) % 1.0
        self._hue = hue
        self._sat = sat
        self.update()
        self.hsv_changed.emit(self._hue, self._sat)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pick_at(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._pick_at(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)


class ColorPanel(QFrame):
    """HSV color wheel, brightness slider, and synchronized HEX / RGB controls."""

    color_changed = Signal(str)

    def __init__(self, initial_color: str = DEFAULT_FOLDER_COLOR, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._current_hex = normalize_hex(initial_color)
        self._hue, self._sat, self._val = self._hex_to_hsv(self._current_hex)
        self._syncing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Folder Color")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()

        self._active_chip = QFrame()
        self._active_chip.setFixedSize(22, 22)
        header.addWidget(self._active_chip)

        self._picker_btn = QPushButton("System Picker...")
        self._picker_btn.setObjectName("SegmentButton")
        self._picker_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._picker_btn.clicked.connect(self._open_color_dialog)
        header.addWidget(self._picker_btn)
        root.addLayout(header)

        # Color wheel centered cleanly
        wheel_wrap = QHBoxLayout()
        wheel_wrap.addStretch()
        self.wheel = ColorWheelWidget(diameter=158, parent=self)
        self.wheel.hsv_changed.connect(self._on_wheel_hsv_changed)
        wheel_wrap.addWidget(self.wheel)
        wheel_wrap.addStretch()
        root.addLayout(wheel_wrap)

        # Brightness (Value) slider
        bright_row = QHBoxLayout()
        bright_row.setSpacing(8)
        b_lbl = QLabel("Brightness")
        b_lbl.setObjectName("MutedText")
        bright_row.addWidget(b_lbl)

        self._brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self._brightness_slider.setRange(0, 100)
        self._brightness_slider.valueChanged.connect(self._on_brightness_changed)
        bright_row.addWidget(self._brightness_slider, 1)

        self._brightness_val = QLabel("95%")
        self._brightness_val.setFixedWidth(36)
        self._brightness_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._brightness_val.setObjectName("MutedText")
        bright_row.addWidget(self._brightness_val)
        root.addLayout(bright_row)

        # Synchronized HEX + RGB inputs
        inputs_row = QHBoxLayout()
        inputs_row.setSpacing(6)

        lbl_hex = QLabel("HEX")
        lbl_hex.setObjectName("MutedText")
        inputs_row.addWidget(lbl_hex)

        self._hex_input = QLineEdit()
        self._hex_input.setMaxLength(7)
        self._hex_input.setFixedWidth(84)
        self._hex_input.textEdited.connect(self._on_hex_live_edited)
        self._hex_input.editingFinished.connect(self._on_hex_finished)
        inputs_row.addWidget(self._hex_input)

        self._rgb_spins: list[QSpinBox] = []
        for axis in ("R", "G", "B"):
            lbl = QLabel(axis)
            lbl.setObjectName("MutedText")
            inputs_row.addWidget(lbl)
            spin = QSpinBox()
            spin.setRange(0, 255)
            spin.setFixedWidth(56)
            spin.valueChanged.connect(self._on_rgb_changed)
            self._rgb_spins.append(spin)
            inputs_row.addWidget(spin)

        inputs_row.addStretch()
        root.addLayout(inputs_row)

        self.set_color(self._current_hex, emit=False)

    @staticmethod
    def _hex_to_hsv(color_hex: str) -> tuple[float, float, float]:
        r, g, b = hex_to_rgb(color_hex)
        return colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)

    def current_color(self) -> str:
        return self._current_hex

    def set_color(self, color_hex: str, emit: bool = True, update_hsv: bool = True) -> None:
        norm = normalize_hex(color_hex)
        self._current_hex = norm
        r, g, b = hex_to_rgb(norm)
        if update_hsv:
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            # Keep existing hue/sat when brightness reaches 0 so wheel handle stays put
            if v > 0.0:
                if s > 0.0:
                    self._hue = h
                self._sat = s
            self._val = v

        self._syncing = True
        try:
            self._hex_input.setText(norm)
            for spin, val in zip(self._rgb_spins, (r, g, b)):
                spin.setValue(val)
            b_pct = int(round(self._val * 100))
            self._brightness_slider.setValue(b_pct)
            self._brightness_val.setText(f"{b_pct}%")
            self.wheel.set_hsv(self._hue, self._sat, self._val)
            self._active_chip.setStyleSheet(
                f"background-color: {norm}; border: 1px solid rgba(128,128,128,0.4); border-radius: 6px;"
            )
        finally:
            self._syncing = False

        if emit:
            self.color_changed.emit(norm)

    def _apply_hsv(self, emit: bool = True) -> None:
        rf, gf, bf = colorsys.hsv_to_rgb(self._hue, self._sat, self._val)
        hex_code = rgb_to_hex(int(round(rf * 255)), int(round(gf * 255)), int(round(bf * 255)))
        self.set_color(hex_code, emit=emit, update_hsv=False)

    def _on_wheel_hsv_changed(self, hue: float, sat: float) -> None:
        if self._syncing:
            return
        self._hue = hue
        self._sat = sat
        if self._val <= 0.02:
            self._val = 0.85
        self._apply_hsv(emit=True)

    def _on_brightness_changed(self, pct: int) -> None:
        self._brightness_val.setText(f"{pct}%")
        if self._syncing:
            return
        self._val = pct / 100.0
        self._apply_hsv(emit=True)

    def _on_hex_live_edited(self, text: str) -> None:
        if self._syncing:
            return
        cleaned = text.strip()
        if cleaned.startswith("#"):
            cleaned = cleaned[1:]
        if len(cleaned) == 6 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
            norm = f"#{cleaned.upper()}"
            self.set_color(norm, emit=True)
            # Restore cursor position cleanly
            self._hex_input.setCursorPosition(len(self._hex_input.text()))

    def _on_hex_finished(self) -> None:
        if self._syncing:
            return
        try:
            norm = normalize_hex(self._hex_input.text())
        except ValueError:
            self._hex_input.setText(self._current_hex)
            return
        self.set_color(norm, emit=True)

    def _on_rgb_changed(self) -> None:
        if self._syncing:
            return
        r, g, b = (s.value() for s in self._rgb_spins)
        self.set_color(rgb_to_hex(r, g, b), emit=True)

    def _open_color_dialog(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._current_hex), self, "Select Folder Color")
        if chosen.isValid():
            self.set_color(chosen.name().upper(), emit=True)
