"""Windows-style Color Inspector matching the Pale prototype mockup (Screenshot 2)."""

from __future__ import annotations

import colorsys

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pale.config.palettes import (
    DEFAULT_FOLDER_COLOR,
    hex_to_rgb,
    normalize_hex,
    rgb_to_hex,
)
from pale.config.settings import CUSTOM_COLOR_SLOTS

# 48 classic Windows Basic Colors (6 rows x 8 columns)
BASIC_COLORS: list[str] = [
    "#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#C0C0C0",
    "#808080", "#FF0000", "#00FF00", "#FFFF00", "#0000FF", "#FF00FF", "#00FFFF", "#FFFFFF",
    "#400000", "#804000", "#004000", "#004040", "#000040", "#400040", "#400080", "#808080",
    "#FF8080", "#FFFF80", "#80FF80", "#00FF80", "#80FFFF", "#0080FF", "#FF80C0", "#FF80FF",
    "#FF0080", "#FF8000", "#80FF00", "#00FF40", "#00FFFF", "#0080C0", "#8080C0", "#FF00FF",
    "#804040", "#FF8040", "#008080", "#004080", "#8080FF", "#800040", "#FF0080", "#804000",
]


class ColorSpectrumBox(QWidget):
    """2D Hue (horizontal) x Saturation (vertical) color spectrum with crosshair."""

    hs_changed = Signal(float, float)

    def __init__(self, width: int = 186, height: int = 148, parent=None) -> None:
        super().__init__(parent)
        self._w = width
        self._h = height
        self._hue = 0.11  # 0..1
        self._sat = 0.90  # 0..1 (1 at top, 0 at bottom)
        self._lum = 0.55  # 0..1
        self._cached_img: QImage | None = None
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_hs(self, hue: float, sat: float) -> None:
        self._hue = hue % 1.0
        self._sat = max(0.0, min(1.0, sat))
        self.update()

    def _ensure_image(self) -> QImage:
        if self._cached_img is not None:
            return self._cached_img

        w, h = self._w, self._h
        buf = bytearray(w * h * 4)
        idx = 0
        for y in range(h):
            sat = 1.0 - (y / max(1, h - 1))
            for x in range(w):
                hue = x / max(1, w - 1)
                rf, gf, bf = colorsys.hls_to_rgb(hue, 0.5, sat)
                buf[idx] = int(round(rf * 255))
                buf[idx + 1] = int(round(gf * 255))
                buf[idx + 2] = int(round(bf * 255))
                buf[idx + 3] = 255
                idx += 4
        self._cached_img = QImage(bytes(buf), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        return self._cached_img

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawImage(0, 0, self._ensure_image())
        painter.setPen(QPen(QColor("#9A9A9A"), 1.0))
        painter.drawRect(0, 0, self._w - 1, self._h - 1)

        px = self._hue * (self._w - 1)
        py = (1.0 - self._sat) * (self._h - 1)
        painter.setPen(QPen(QColor("#000000"), 1.5))
        painter.drawLine(QPointF(px - 6, py), QPointF(px + 6, py))
        painter.drawLine(QPointF(px, py - 6), QPointF(px, py + 6))

    def _pick_at(self, pos: QPointF) -> None:
        x = max(0.0, min(float(self._w - 1), pos.x()))
        y = max(0.0, min(float(self._h - 1), pos.y()))
        self._hue = x / max(1, self._w - 1)
        self._sat = 1.0 - (y / max(1, self._h - 1))
        self.update()
        self.hs_changed.emit(self._hue, self._sat)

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


class LuminanceBar(QWidget):
    """Vertical luminance slider bar (white top -> pure hue mid -> black bottom)."""

    lum_changed = Signal(float)

    def __init__(self, width: int = 24, height: int = 148, parent=None) -> None:
        super().__init__(parent)
        self._w = width
        self._bar_w = 14
        self._h = height
        self._hue = 0.11
        self._sat = 0.90
        self._lum = 0.55
        self._cached_key: tuple[int, int] | None = None
        self._cached_img: QImage | None = None
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.SizeVerCursor)

    def set_hsl(self, hue: float, sat: float, lum: float) -> None:
        self._hue = hue % 1.0
        self._sat = max(0.0, min(1.0, sat))
        self._lum = max(0.0, min(1.0, lum))
        self.update()

    def _ensure_image(self) -> QImage:
        key = (int(round(self._hue * 360)), int(round(self._sat * 100)))
        if self._cached_key == key and self._cached_img is not None:
            return self._cached_img

        w, h = self._bar_w, self._h
        buf = bytearray(w * h * 4)
        idx = 0
        for y in range(h):
            lum = 1.0 - (y / max(1, h - 1))
            rf, gf, bf = colorsys.hls_to_rgb(self._hue, lum, self._sat)
            r, g, b = int(round(rf * 255)), int(round(gf * 255)), int(round(bf * 255))
            for _ in range(w):
                buf[idx] = r
                buf[idx + 1] = g
                buf[idx + 2] = b
                buf[idx + 3] = 255
                idx += 4
        self._cached_key = key
        self._cached_img = QImage(bytes(buf), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        return self._cached_img

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawImage(0, 0, self._ensure_image())
        painter.setPen(QPen(QColor("#9A9A9A"), 1.0))
        painter.drawRect(0, 0, self._bar_w - 1, self._h - 1)

        py = (1.0 - self._lum) * (self._h - 1)
        tri = QPolygonF(
            [
                QPointF(self._bar_w + 1, py),
                QPointF(self._w - 1, py - 4.5),
                QPointF(self._w - 1, py + 4.5),
            ]
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1E1E1E"))
        painter.drawPolygon(tri)

    def _pick_at(self, pos: QPointF) -> None:
        y = max(0.0, min(float(self._h - 1), pos.y()))
        self._lum = 1.0 - (y / max(1, self._h - 1))
        self.update()
        self.lum_changed.emit(self._lum)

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


class _MiniSwatch(QPushButton):
    def __init__(self, hex_code: str = "", parent=None) -> None:
        super().__init__(parent)
        self.hex_code = hex_code
        self.setFixedSize(20, 16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_color(hex_code)

    def set_color(self, hex_code: str, selected: bool = False) -> None:
        self.hex_code = hex_code
        bg = hex_code if hex_code else "#FFFFFF"
        border = "2px solid #1E1E1E" if selected else "1px solid #9A9A9A"
        self.setToolTip(hex_code if hex_code else "Empty custom slot")
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; border: {border}; border-radius: 1px; padding: 0px; }}"
            f"QPushButton:hover {{ border: 1.5px solid #000000; }}"
        )


class ColorPanel(QFrame):
    """Windows-style color inspector: Spectrum box, Luminance bar, HTML HEX, Basic & Custom colors."""

    color_changed = Signal(str)
    custom_colors_changed = Signal(list)

    def __init__(
        self,
        initial_color: str = DEFAULT_FOLDER_COLOR,
        custom_colors: list[str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._current_hex = normalize_hex(initial_color)
        self._hue, self._lum, self._sat = self._hex_to_hls(self._current_hex)
        self._syncing = False
        self._custom_colors = list(custom_colors or [""] * CUSTOM_COLOR_SLOTS)[:CUSTOM_COLOR_SLOTS]
        while len(self._custom_colors) < CUSTOM_COLOR_SLOTS:
            self._custom_colors.append("")
        self._next_custom_idx = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Top row: 2D Hue/Sat Spectrum + Vertical Luminance Bar
        picker_row = QHBoxLayout()
        picker_row.setSpacing(8)
        self.spectrum = ColorSpectrumBox(width=186, height=144, parent=self)
        self.spectrum.hs_changed.connect(self._on_spectrum_changed)
        picker_row.addWidget(self.spectrum)

        self.lum_bar = LuminanceBar(width=24, height=144, parent=self)
        self.lum_bar.lum_changed.connect(self._on_lum_changed)
        picker_row.addWidget(self.lum_bar)
        picker_row.addStretch()
        root.addLayout(picker_row)

        # HTML: [#RRGGBB] row
        html_row = QHBoxLayout()
        html_row.setSpacing(6)
        lbl_html = QLabel("HTML:")
        lbl_html.setObjectName("MutedText")
        html_row.addWidget(lbl_html)

        self._hex_input = QLineEdit()
        self._hex_input.setMaxLength(7)
        self._hex_input.textEdited.connect(self._on_hex_live_edited)
        self._hex_input.editingFinished.connect(self._on_hex_finished)
        html_row.addWidget(self._hex_input, 1)

        self._active_chip = QFrame()
        self._active_chip.setFixedSize(22, 22)
        html_row.addWidget(self._active_chip)
        root.addLayout(html_row)

        # Basic colors (6 x 8)
        lbl_basic = QLabel("Basic colors")
        lbl_basic.setObjectName("MutedText")
        root.addWidget(lbl_basic)

        basic_grid = QGridLayout()
        basic_grid.setSpacing(4)
        self._basic_swatches: list[_MiniSwatch] = []
        self._basic_index_by_hex: dict[str, int] = {}
        self._selected_basic_idx: int | None = None
        for idx, hex_code in enumerate(BASIC_COLORS):
            sw = _MiniSwatch(hex_code, self)
            sw.clicked.connect(lambda _c=False, h=hex_code: self.set_color(h))
            self._basic_swatches.append(sw)
            self._basic_index_by_hex.setdefault(hex_code.upper(), idx)
            basic_grid.addWidget(sw, idx // 8, idx % 8)
        root.addLayout(basic_grid)

        # Custom colors (2 x 8)
        lbl_custom = QLabel("Custom colors")
        lbl_custom.setObjectName("MutedText")
        root.addWidget(lbl_custom)

        custom_grid = QGridLayout()
        custom_grid.setSpacing(4)
        self._custom_swatches: list[_MiniSwatch] = []
        for idx in range(CUSTOM_COLOR_SLOTS):
            sw = _MiniSwatch(self._custom_colors[idx], self)
            sw.clicked.connect(lambda _c=False, i=idx: self._on_custom_slot_clicked(i))
            self._custom_swatches.append(sw)
            custom_grid.addWidget(sw, idx // 8, idx % 8)
        root.addLayout(custom_grid)

        self._add_custom_btn = QPushButton("Add to Custom Colors")
        self._add_custom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_custom_btn.clicked.connect(self.add_current_to_custom)
        root.addWidget(self._add_custom_btn)

        self.set_color(self._current_hex, emit=False)

    @staticmethod
    def _hex_to_hls(color_hex: str) -> tuple[float, float, float]:
        r, g, b = hex_to_rgb(color_hex)
        return colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)

    def current_color(self) -> str:
        return self._current_hex

    def custom_colors(self) -> list[str]:
        return list(self._custom_colors)

    def set_color(self, color_hex: str, emit: bool = True, update_hls: bool = True) -> None:
        norm = normalize_hex(color_hex)
        self._current_hex = norm
        if update_hls:
            h, l, s = self._hex_to_hls(norm)
            if 0.0 < l < 1.0:
                if s > 0.0:
                    self._hue = h
                self._sat = s
            self._lum = l

        self._syncing = True
        try:
            self._hex_input.setText(norm.lower())
            self.spectrum.set_hs(self._hue, self._sat)
            self.lum_bar.set_hsl(self._hue, self._sat, self._lum)
            self._active_chip.setStyleSheet(
                f"background-color: {norm}; border: 1px solid #9A9A9A; border-radius: 3px;"
            )
            new_idx = self._basic_index_by_hex.get(norm)
            if self._selected_basic_idx != new_idx:
                if self._selected_basic_idx is not None:
                    prev_sw = self._basic_swatches[self._selected_basic_idx]
                    prev_sw.set_color(prev_sw.hex_code, selected=False)
                if new_idx is not None:
                    new_sw = self._basic_swatches[new_idx]
                    new_sw.set_color(new_sw.hex_code, selected=True)
                self._selected_basic_idx = new_idx
        finally:
            self._syncing = False

        if emit:
            self.color_changed.emit(norm)

    def _apply_hls(self, emit: bool = True) -> None:
        rf, gf, bf = colorsys.hls_to_rgb(self._hue, self._lum, self._sat)
        hex_code = rgb_to_hex(int(round(rf * 255)), int(round(gf * 255)), int(round(bf * 255)))
        self.set_color(hex_code, emit=emit, update_hls=False)

    def _on_spectrum_changed(self, hue: float, sat: float) -> None:
        if self._syncing:
            return
        self._hue = hue
        self._sat = sat
        if self._lum <= 0.02 or self._lum >= 0.98:
            self._lum = 0.5
        self._apply_hls(emit=True)

    def _on_lum_changed(self, lum: float) -> None:
        if self._syncing:
            return
        self._lum = lum
        self._apply_hls(emit=True)

    def _on_hex_live_edited(self, text: str) -> None:
        if self._syncing:
            return
        cleaned = text.strip()
        if cleaned.startswith("#"):
            cleaned = cleaned[1:]
        if len(cleaned) == 6 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
            norm = f"#{cleaned.upper()}"
            self.set_color(norm, emit=True)
            self._hex_input.setCursorPosition(len(self._hex_input.text()))

    def _on_hex_finished(self) -> None:
        if self._syncing:
            return
        try:
            norm = normalize_hex(self._hex_input.text())
        except ValueError:
            self._hex_input.setText(self._current_hex.lower())
            return
        self.set_color(norm, emit=True)

    def _on_custom_slot_clicked(self, index: int) -> None:
        self._next_custom_idx = index
        hex_val = self._custom_colors[index]
        if hex_val:
            self.set_color(hex_val, emit=True)

    def add_current_to_custom(self) -> None:
        idx = self._next_custom_idx
        self._custom_colors[idx] = self._current_hex
        self._custom_swatches[idx].set_color(self._current_hex)
        self._next_custom_idx = (idx + 1) % CUSTOM_COLOR_SLOTS
        self.custom_colors_changed.emit(list(self._custom_colors))


class ColorPickerDialog(QDialog):
    """Draggable dialog reusing ``ColorPanel`` with OK and Cancel buttons."""

    color_changed = Signal(str)

    def __init__(
        self,
        initial_color: str = DEFAULT_FOLDER_COLOR,
        custom_colors: list[str] | None = None,
        title: str = "Select Custom Color",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._drag_origin: QPoint | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.panel = ColorPanel(
            initial_color=initial_color,
            custom_colors=custom_colors,
            parent=self,
        )
        self.panel.color_changed.connect(self.color_changed.emit)
        layout.addWidget(self.panel)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)

        self.ok_btn = QPushButton("OK")
        self.ok_btn.setObjectName("PrimaryButton")
        self.ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.ok_btn)
        layout.addLayout(btn_row)

    def selected_color(self) -> str:
        return self.panel.current_color()

    def custom_colors(self) -> list[str]:
        return self.panel.custom_colors()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_origin is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)
