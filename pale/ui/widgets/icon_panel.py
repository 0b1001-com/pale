"""Badge Inspector panel: built-in SVG badges, image import, stacked controls, and Remove Badge."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pale.core.models import IconMode, TintMode
from pale.icons.library import IconLibrary
from pale.ui.widgets.color_panel import ColorPickerDialog
from pale.ui.widgets.qt_image import svg_to_qicon


class IconPanel(QFrame):
    """Right-side Badge Inspector with stacked label-over-slider controls matching TextPanel."""

    spec_changed = Signal()
    custom_colors_updated = Signal(list)

    def __init__(
        self,
        library: IconLibrary,
        custom_colors_provider: Callable[[], list[str]] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._library = library
        self._custom_colors_provider = custom_colors_provider
        self._mode = IconMode.COLOR_ONLY
        self._builtin_id: str | None = "star"
        self._icon_source: str | None = None
        self._category = "All"
        self._icon_color_hex = "#1A1A1A"
        self._tint_mode = TintMode.AUTO
        self._tint_color_hex = "#FFFFFF"
        self._tile_buttons: dict[str, QPushButton] = {}
        self._syncing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(8)

        # Custom image import bar
        import_row = QHBoxLayout()
        import_row.setSpacing(6)
        self._import_btn = QPushButton("Import Image (PNG, JPG, SVG, ICO)...")
        self._import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._import_btn.clicked.connect(self._browse_custom_image)
        import_row.addWidget(self._import_btn, 1)

        self._clear_source_btn = QPushButton("Clear")
        self._clear_source_btn.setObjectName("SegmentButton")
        self._clear_source_btn.setVisible(False)
        self._clear_source_btn.clicked.connect(self._clear_custom_source)
        import_row.addWidget(self._clear_source_btn)
        root.addLayout(import_row)

        # Search + Category filter
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Search badges...")
        self._search_edit.textChanged.connect(self._rebuild_icon_grid)
        search_row.addWidget(self._search_edit, 1)

        self._category_combo = QComboBox()
        self._category_combo.addItems(self._library.categories())
        self._category_combo.currentTextChanged.connect(self._on_category_changed)
        search_row.addWidget(self._category_combo)
        root.addLayout(search_row)

        # Scrollable badge grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(104)
        scroll.setMaximumHeight(132)
        self._grid_container = QWidget()
        self._grid_layout = QGridLayout(self._grid_container)
        self._grid_layout.setContentsMargins(2, 2, 2, 2)
        self._grid_layout.setSpacing(6)
        scroll.setWidget(self._grid_container)
        root.addWidget(scroll)

        # Consistent stacked controls (Label -> Slider/Control underneath, matching TextPanel)
        controls = QWidget()
        c_layout = QVBoxLayout(controls)
        c_layout.setContentsMargins(0, 2, 0, 2)
        c_layout.setSpacing(6)

        self._scale_slider = self._make_slider(20, 100, 52)
        self._pad_slider = self._make_slider(0, 30, 6)
        self._ox_slider = self._make_slider(-50, 50, 0)
        self._oy_slider = self._make_slider(-50, 50, 4)

        for lbl_text, slider in (
            ("Scale", self._scale_slider),
            ("Padding", self._pad_slider),
            ("Offset X", self._ox_slider),
            ("Offset Y", self._oy_slider),
        ):
            lbl = QLabel(lbl_text)
            lbl.setObjectName("MutedText")
            c_layout.addWidget(lbl)
            c_layout.addWidget(slider)

        tint_lbl = QLabel("Tint")
        tint_lbl.setObjectName("MutedText")
        c_layout.addWidget(tint_lbl)

        self._tint_combo = QComboBox()
        self._tint_combo.addItem("Auto Contrast", TintMode.AUTO.value)
        self._tint_combo.addItem("Original Colors", TintMode.ORIGINAL.value)
        self._tint_combo.addItem("Custom Color...", TintMode.CUSTOM.value)
        self._tint_combo.activated.connect(self._on_tint_activated)
        c_layout.addWidget(self._tint_combo)

        self._controls_box = controls
        root.addWidget(controls)

        self._remove_badge_btn = QPushButton("Remove Badge")
        self._remove_badge_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_badge_btn.clicked.connect(self.remove_badge)
        root.addWidget(self._remove_badge_btn)

        self._rebuild_icon_grid()
        self._set_mode(IconMode.COLOR_ONLY, emit=False)

    def _make_slider(self, minimum: int, maximum: int, value: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        slider.valueChanged.connect(lambda _v: self.spec_changed.emit() if not self._syncing else None)
        return slider

    def set_theme_icon_color(self, hex_color: str) -> None:
        self._icon_color_hex = hex_color
        self._rebuild_icon_grid()

    def _on_category_changed(self, cat: str) -> None:
        self._category = cat
        self._rebuild_icon_grid()

    def _rebuild_icon_grid(self) -> None:
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._tile_buttons.clear()

        entries = self._library.search(self._search_edit.text(), self._category)
        cols = 4
        for idx, entry in enumerate(entries):
            btn = QPushButton()
            btn.setObjectName("IconTile")
            btn.setFixedSize(48, 42)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(f"{entry.name} ({entry.category})")
            btn.setIcon(svg_to_qicon(entry.svg_path, size=22, color_hex=self._icon_color_hex))
            btn.setIconSize(QSize(20, 20))
            btn.setChecked(
                self._mode == IconMode.BADGE
                and self._icon_source is None
                and entry.id == self._builtin_id
            )
            btn.clicked.connect(lambda _c=False, eid=entry.id: self._select_builtin(eid))
            self._tile_buttons[entry.id] = btn
            self._grid_layout.addWidget(btn, idx // cols, idx % cols)

    def _select_builtin(self, icon_id: str) -> None:
        self._builtin_id = icon_id
        self._icon_source = None
        self._clear_source_btn.setVisible(False)
        self._set_mode(IconMode.BADGE, emit=False)
        for eid, btn in self._tile_buttons.items():
            btn.setChecked(eid == icon_id)
        self.spec_changed.emit()

    def _browse_custom_image(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Badge Image",
            "",
            "Images (*.png *.jpg *.jpeg *.svg *.ico)",
        )
        if file_path:
            self._icon_source = file_path
            self._clear_source_btn.setVisible(True)
            self._set_mode(IconMode.BADGE, emit=False)
            for btn in self._tile_buttons.values():
                btn.setChecked(False)
            self.spec_changed.emit()

    def _clear_custom_source(self) -> None:
        self._icon_source = None
        self._clear_source_btn.setVisible(False)
        for eid, btn in self._tile_buttons.items():
            btn.setChecked(self._mode == IconMode.BADGE and eid == self._builtin_id)
        self.spec_changed.emit()

    def remove_badge(self) -> None:
        """Clear badge and revert to folder color only."""
        self._icon_source = None
        self._clear_source_btn.setVisible(False)
        self._set_mode(IconMode.COLOR_ONLY, emit=False)
        for btn in self._tile_buttons.values():
            btn.setChecked(False)
        self.spec_changed.emit()

    remove_icon = remove_badge

    def _set_mode(self, mode: IconMode, emit: bool = True) -> None:
        self._mode = IconMode.BADGE if mode != IconMode.COLOR_ONLY else IconMode.COLOR_ONLY
        self._controls_box.setEnabled(self._mode == IconMode.BADGE)
        self._remove_badge_btn.setEnabled(self._mode == IconMode.BADGE)
        if emit:
            self.spec_changed.emit()

    def _on_tint_activated(self, index: int) -> None:
        if self._syncing:
            return
        val = TintMode(self._tint_combo.itemData(index))
        if val == TintMode.CUSTOM:
            prev_mode = self._tint_mode
            prev_color = self._tint_color_hex
            custom_palette = self._custom_colors_provider() if self._custom_colors_provider else None
            dlg = ColorPickerDialog(
                initial_color=self._tint_color_hex,
                custom_colors=custom_palette,
                title="Custom Badge Color",
                parent=self,
            )

            def _on_live_color(hex_code: str) -> None:
                self._tint_mode = TintMode.CUSTOM
                self._tint_color_hex = hex_code
                self.spec_changed.emit()

            dlg.color_changed.connect(_on_live_color)
            if dlg.exec() == ColorPickerDialog.DialogCode.Accepted:
                self._tint_mode = TintMode.CUSTOM
                self._tint_color_hex = dlg.selected_color()
                self.custom_colors_updated.emit(dlg.custom_colors())
                self.spec_changed.emit()
            else:
                self._tint_mode = prev_mode
                self._tint_color_hex = prev_color
                self._sync_tint_combo()
                self.spec_changed.emit()
        else:
            self._tint_mode = val
            self.spec_changed.emit()

    def _sync_tint_combo(self) -> None:
        self._syncing = True
        try:
            idx = self._tint_combo.findData(self._tint_mode.value)
            if idx >= 0:
                self._tint_combo.setCurrentIndex(idx)
        finally:
            self._syncing = False

    def values(self) -> dict:
        return {
            "mode": self._mode,
            "builtin_icon_id": self._builtin_id,
            "icon_source": self._icon_source,
            "scale": self._scale_slider.value() / 100.0,
            "padding": self._pad_slider.value(),
            "offset_x": self._ox_slider.value(),
            "offset_y": self._oy_slider.value(),
            "tint_mode": self._tint_mode,
            "tint_color_hex": self._tint_color_hex,
        }

    def load_values(
        self,
        mode: IconMode,
        builtin_icon_id: str | None,
        icon_source: str | None,
        scale: float,
        padding: int,
        offset_x: int,
        offset_y: int,
        tint_mode: TintMode,
        tint_color_hex: str,
    ) -> None:
        self._syncing = True
        try:
            self._builtin_id = builtin_icon_id or "star"
            self._icon_source = icon_source
            self._clear_source_btn.setVisible(bool(icon_source))
            self._scale_slider.setValue(int(round(scale * 100)))
            self._pad_slider.setValue(padding)
            self._ox_slider.setValue(offset_x)
            self._oy_slider.setValue(offset_y)
            self._tint_mode = tint_mode
            self._tint_color_hex = tint_color_hex
            self._set_mode(mode, emit=False)
            for eid, btn in self._tile_buttons.items():
                btn.setChecked(
                    self._mode == IconMode.BADGE
                    and self._icon_source is None
                    and eid == self._builtin_id
                )
        finally:
            self._syncing = False
        self._sync_tint_combo()
