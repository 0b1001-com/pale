"""Collapsible Fluent navigation sidebar rail."""

from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
)

from pale.config.paths import resource_path
from pale.ui.widgets.qt_image import render_brand_logo_pixmap


class SidebarNav(QFrame):
    """Collapsible navigation rail switching between Customize, Presets, History, and Settings."""

    page_requested = Signal(str)
    theme_toggle_requested = Signal()
    collapse_toggled = Signal(bool)

    EXPANDED_WIDTH = 196
    COLLAPSED_WIDTH = 56

    _NAV_ITEMS: list[tuple[str, str, str]] = [
        ("customize", "\u2728", "Customize"),
        ("presets", "\u25A6", "Presets"),
        ("history", "\u23F2", "History"),
        ("settings", "\u2699", "Settings"),
    ]

    def __init__(self, collapsed: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self._collapsed = collapsed
        self._current_page = "customize"
        self._buttons: dict[str, QPushButton] = {}
        self._theme_is_dark = False

        target_w = self.COLLAPSED_WIDTH if collapsed else self.EXPANDED_WIDTH
        self.setFixedWidth(target_w)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(4, 2, 4, 2)
        header_row.setSpacing(8)

        self._logo_label = QLabel()
        self._logo_label.setFixedSize(26, 26)
        self._logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_svg = resource_path("assets/pale_logo.svg")
        if logo_svg.exists():
            self._logo_label.setPixmap(render_brand_logo_pixmap(logo_svg, size=26))
        header_row.addWidget(self._logo_label)

        self._brand_label = QLabel("Pale")
        self._brand_label.setObjectName("SectionTitle")
        header_row.addWidget(self._brand_label, 1)

        self._toggle_btn = QPushButton("\u2630")
        self._toggle_btn.setObjectName("GhostButton")
        self._toggle_btn.setFixedWidth(34)
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.setToolTip("Collapse or expand navigation sidebar")
        self._toggle_btn.clicked.connect(self.toggle_collapsed)
        header_row.addWidget(self._toggle_btn)

        layout.addLayout(header_row)

        layout.addSpacing(8)

        for key, glyph, label in self._NAV_ITEMS:
            btn = QPushButton(f"{glyph}   {label}" if not collapsed else glyph)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(label)
            btn.setProperty("selected", key == self._current_page)
            btn.clicked.connect(lambda checked=False, k=key: self._on_nav_clicked(k))
            self._buttons[key] = btn
            layout.addWidget(btn)

        layout.addItem(QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))

        self._theme_btn = QPushButton()
        self._theme_btn.setObjectName("GhostButton")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.setToolTip("Switch Light / Dark Theme")
        self._theme_btn.clicked.connect(self.theme_toggle_requested.emit)
        layout.addWidget(self._theme_btn)

        self._anim = QPropertyAnimation(self, b"maximumWidth")
        self._anim.setDuration(140)
        self._anim_min = QPropertyAnimation(self, b"minimumWidth")
        self._anim_min.setDuration(140)

        self._refresh_labels()

    def set_theme_dark(self, is_dark: bool) -> None:
        self._theme_is_dark = is_dark
        self._refresh_labels()

    def set_current_page(self, page_key: str) -> None:
        self._current_page = page_key
        for key, btn in self._buttons.items():
            btn.setProperty("selected", key == page_key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_nav_clicked(self, key: str) -> None:
        self.set_current_page(key)
        self.page_requested.emit(key)

    def is_collapsed(self) -> bool:
        return self._collapsed

    def toggle_collapsed(self) -> None:
        self._collapsed = not self._collapsed
        target = self.COLLAPSED_WIDTH if self._collapsed else self.EXPANDED_WIDTH
        self._anim.stop()
        self._anim_min.stop()
        self._anim.setStartValue(self.width())
        self._anim.setEndValue(target)
        self._anim_min.setStartValue(self.width())
        self._anim_min.setEndValue(target)
        self._anim.start()
        self._anim_min.start()
        self._refresh_labels()
        self.collapse_toggled.emit(self._collapsed)

    def _refresh_labels(self) -> None:
        self._brand_label.setVisible(not self._collapsed)
        self._logo_label.setVisible(not self._collapsed)
        if self._collapsed:
            self._toggle_btn.setText("\u2630")
            for key, glyph, _label in self._NAV_ITEMS:
                self._buttons[key].setText(glyph)
            self._theme_btn.setText("\u2600" if self._theme_is_dark else "\u263E")
        else:
            self._toggle_btn.setText("\u2630")
            for key, glyph, label in self._NAV_ITEMS:
                self._buttons[key].setText(f"{glyph}   {label}")
            self._theme_btn.setText(
                "\u2600   Light Mode" if self._theme_is_dark else "\u263E   Dark Mode"
            )
