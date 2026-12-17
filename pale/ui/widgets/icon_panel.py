"""Icon Inspector panel: built-in SVG library, external image import, transforms, and Remove Icon."""

from __future__ import annotations

from pathlib import Path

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
from pale.ui.widgets.qt_image import svg_to_qicon


class IconPanel(QFrame):
    """Right-side Icon Inspector for badge/replace symbols, built-in icons, and custom images."""

    spec_changed = Signal()

    def __init__(self, library: IconLibrary, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._library = library
        self._mode = IconMode.COLOR_ONLY
        self._builtin_id: str | None = "star"
        self._icon_source: str | None = None
        self._category = "All"
        self._icon_color_hex = "#303030"
        self._tile_buttons: dict[str, QPushButton] = {}
        self._syncing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Mode segmented buttons (Badge vs Replace; Remove Icon returns to Color Only)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(4)
        self._mode_buttons: dict[IconMode, QPushButton] = {}
        for mode, label in (
            (IconMode.BADGE, "Folder Badge"),
            (IconMode.REPLACE, "Replace Icon"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("SegmentButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, m=mode: self._set_mode(m))
            self._mode_buttons[mode] = btn
            mode_row.addWidget(btn)
        root.addLayout(mode_row)

        # Custom image import bar
        import_row = QHBoxLayout()
        import_row.setSpacing(6)
        self._import_btn = QPushButton("Import PNG / JPG / SVG / ICO...")
        self._import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._import_btn.clicked.connect(self._browse_custom_image)
        import_row.addWidget(self._import_btn, 1)

        self._clear_source_btn = QPushButton("Clear")
        self._clear_source_btn.setObjectName("SegmentButton")
        self._clear_source_btn.setVisible(False)
        self._clear_source_btn.clicked.connect(self._clear_custom_source)
        import_row.addWidget(self._clear_source_btn)
        root.addLayout(import_row)

        self._source_label = QLabel("Click an icon below to apply")
        self._source_label.setObjectName("MutedText")
        root.addWidget(self._source_label)

        # Search + Category filter
        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Search icons...")
        self._search_edit.textChanged.connect(self._rebuild_icon_grid)
        search_row.addWidget(self._search_edit, 1)

        self._category_combo = QComboBox()
        self._category_combo.addItems(self._library.categories())
        self._category_combo.currentTextChanged.connect(self._on_category_changed)
        search_row.addWidget(self._category_combo)
        root.addLayout(search_row)

        # Scrollable icon grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(110)
        scroll.setMaximumHeight(150)
        self._grid_container = QWidget()
        self._grid_layout = QGridLayout(self._grid_container)
        self._grid_layout.setContentsMargins(2, 2, 2, 2)
        self._grid_layout.setSpacing(5)
        scroll.setWidget(self._grid_container)
        root.addWidget(scroll)

        # Transform & Tint controls
        controls = QFrame()
        controls.setObjectName("SubtleCard")
        c_layout = QGridLayout(controls)
        c_layout.setContentsMargins(8, 6, 8, 6)
        c_layout.setSpacing(5)

        self._scale_slider, self._scale_val = self._make_slider(20, 100, 52, "%")
        self._pad_slider, self._pad_val = self._make_slider(0, 30, 6, "%")
        self._ox_slider, self._ox_val = self._make_slider(-50, 50, 0, "")
        self._oy_slider, self._oy_val = self._make_slider(-50, 50, 4, "")

        rows = [
            ("Scale", self._scale_slider, self._scale_val),
            ("Padding", self._pad_slider, self._pad_val),
            ("Offset X", self._ox_slider, self._ox_val),
            ("Offset Y", self._oy_slider, self._oy_val),
        ]
        for idx, (lbl_text, slider, val_lbl) in enumerate(rows):
            lbl = QLabel(lbl_text)
            lbl.setObjectName("MutedText")
            c_layout.addWidget(lbl, idx, 0)
            c_layout.addWidget(slider, idx, 1)
            c_layout.addWidget(val_lbl, idx, 2)

        tint_row = QHBoxLayout()
        tint_lbl = QLabel("Tint")
        tint_lbl.setObjectName("MutedText")
        tint_row.addWidget(tint_lbl)

        self._tint_combo = QComboBox()
        self._tint_combo.addItem("Auto Contrast", TintMode.AUTO.value)
        self._tint_combo.addItem("Original Colors", TintMode.ORIGINAL.value)
        self._tint_combo.addItem("Custom Color", TintMode.CUSTOM.value)
        self._tint_combo.currentIndexChanged.connect(self._on_tint_changed)
        tint_row.addWidget(self._tint_combo, 1)

        self._tint_hex_edit = QLineEdit("#FFFFFF")
        self._tint_hex_edit.setFixedWidth(70)
        self._tint_hex_edit.setVisible(False)
        self._tint_hex_edit.editingFinished.connect(lambda: self.spec_changed.emit())
        tint_row.addWidget(self._tint_hex_edit)

        c_layout.addLayout(tint_row, 4, 0, 1, 3)
        self._controls_box = controls
        root.addWidget(controls)

        self._remove_icon_btn = QPushButton("Remove Icon")
        self._remove_icon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_icon_btn.clicked.connect(self.remove_icon)
        root.addWidget(self._remove_icon_btn)

        self._rebuild_icon_grid()
        self._set_mode(IconMode.COLOR_ONLY, emit=False)

    def _make_slider(self, minimum: int, maximum: int, value: int, suffix: str) -> tuple[QSlider, QLabel]:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        val_lbl = QLabel(f"{value}{suffix}")
        val_lbl.setFixedWidth(34)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setObjectName("MutedText")

        def _on_change(v: int) -> None:
            val_lbl.setText(f"{v}{suffix}")
            if not self._syncing:
                self.spec_changed.emit()

        slider.valueChanged.connect(_on_change)
        return slider, val_lbl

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
        cols = 5
        for idx, entry in enumerate(entries):
            btn = QPushButton()
            btn.setObjectName("IconTile")
            btn.setFixedSize(40, 40)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(f"{entry.name} ({entry.category})")
            btn.setIcon(svg_to_qicon(entry.svg_path, size=22, color_hex=self._icon_color_hex))
            btn.setIconSize(QSize(20, 20))
            btn.setChecked(
                self._mode != IconMode.COLOR_ONLY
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
        self._source_label.setText(f"Built-in icon: {icon_id}")
        if self._mode == IconMode.COLOR_ONLY:
            self._set_mode(IconMode.BADGE, emit=False)
        for eid, btn in self._tile_buttons.items():
            btn.setChecked(eid == icon_id)
        self.spec_changed.emit()

    def _browse_custom_image(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Custom Icon or Image",
            "",
            "Images (*.png *.jpg *.jpeg *.svg *.ico)",
        )
        if file_path:
            self._icon_source = file_path
            self._clear_source_btn.setVisible(True)
            self._source_label.setText(f"Imported: {Path(file_path).name}")
            if self._mode == IconMode.COLOR_ONLY:
                self._set_mode(IconMode.BADGE, emit=False)
            for btn in self._tile_buttons.values():
                btn.setChecked(False)
            self.spec_changed.emit()

    def _clear_custom_source(self) -> None:
        self._icon_source = None
        self._clear_source_btn.setVisible(False)
        self._source_label.setText(
            f"Built-in icon: {self._builtin_id}" if self._builtin_id else "Click an icon below to apply"
        )
        for eid, btn in self._tile_buttons.items():
            btn.setChecked(self._mode != IconMode.COLOR_ONLY and eid == self._builtin_id)
        self.spec_changed.emit()

    def remove_icon(self) -> None:
        """Clear badge/replace icon and revert to folder color only."""
        self._icon_source = None
        self._clear_source_btn.setVisible(False)
        self._source_label.setText("No icon applied")
        self._set_mode(IconMode.COLOR_ONLY, emit=False)
        for btn in self._tile_buttons.values():
            btn.setChecked(False)
        self.spec_changed.emit()

    def _set_mode(self, mode: IconMode, emit: bool = True) -> None:
        self._mode = mode
        for m, btn in self._mode_buttons.items():
            btn.setChecked(m == mode)
        self._controls_box.setEnabled(mode != IconMode.COLOR_ONLY)
        self._remove_icon_btn.setEnabled(mode != IconMode.COLOR_ONLY)
        if emit:
            self.spec_changed.emit()

    def _on_tint_changed(self) -> None:
        tint_val = self._tint_combo.currentData()
        self._tint_hex_edit.setVisible(tint_val == TintMode.CUSTOM.value)
        if not self._syncing:
            self.spec_changed.emit()

    def values(self) -> dict:
        tint_mode = TintMode(self._tint_combo.currentData())
        tint_hex = self._tint_hex_edit.text().strip() or "#FFFFFF"
        if not tint_hex.startswith("#") or len(tint_hex) not in (4, 7):
            tint_hex = "#FFFFFF"
        return {
            "mode": self._mode,
            "builtin_icon_id": self._builtin_id,
            "icon_source": self._icon_source,
            "scale": self._scale_slider.value() / 100.0,
            "padding": self._pad_slider.value(),
            "offset_x": self._ox_slider.value(),
            "offset_y": self._oy_slider.value(),
            "tint_mode": tint_mode,
            "tint_color_hex": tint_hex,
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
            if icon_source:
                self._source_label.setText(f"Imported: {Path(icon_source).name}")
            elif mode != IconMode.COLOR_ONLY:
                self._source_label.setText(f"Built-in icon: {self._builtin_id}")
            else:
                self._source_label.setText("Click an icon below to apply")
            self._scale_slider.setValue(int(round(scale * 100)))
            self._pad_slider.setValue(padding)
            self._ox_slider.setValue(offset_x)
            self._oy_slider.setValue(offset_y)
            idx = self._tint_combo.findData(tint_mode.value)
            if idx >= 0:
                self._tint_combo.setCurrentIndex(idx)
            self._tint_hex_edit.setText(tint_color_hex)
            self._tint_hex_edit.setVisible(tint_mode == TintMode.CUSTOM)
            self._set_mode(mode, emit=False)
            for eid, btn in self._tile_buttons.items():
                btn.setChecked(
                    mode != IconMode.COLOR_ONLY
                    and self._icon_source is None
                    and eid == self._builtin_id
                )
        finally:
            self._syncing = False
