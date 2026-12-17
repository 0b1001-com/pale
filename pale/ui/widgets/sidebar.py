"""Minimal collapsible left sidebar matching the Pale prototype mockups."""

from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QSizePolicy, QSpacerItem, QVBoxLayout


class SidebarNav(QFrame):
    """Collapsible light-gray navigation panel with hamburger toggle and underlined links."""

    page_requested = Signal(str)
    theme_toggle_requested = Signal()
    collapse_toggled = Signal(bool)

    EXPANDED_WIDTH = 166
    COLLAPSED_WIDTH = 52

    _NAV_ITEMS: list[tuple[str, str, str]] = [
        ("customize", "\u2728", "Customize"),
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
        layout.setContentsMargins(14, 12, 12, 12)
        layout.setSpacing(6)

        self._toggle_btn = QPushButton("\u2630")
        self._toggle_btn.setObjectName("GhostButton")
        self._toggle_btn.setFixedSize(34, 30)
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.setToolTip("Collapse or expand navigation sidebar")
        self._toggle_btn.setStyleSheet("font-size: 20px; padding: 0px;")
        self._toggle_btn.clicked.connect(self.toggle_collapsed)
        layout.addWidget(self._toggle_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addSpacing(14)

        for key, _glyph, label in self._NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("NavLink")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(label)
            btn.setProperty("selected", key == self._current_page)
            btn.clicked.connect(lambda _c=False, k=key: self._on_nav_clicked(k))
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
        if self._collapsed:
            for key, glyph, _label in self._NAV_ITEMS:
                self._buttons[key].setText(glyph)
                self._buttons[key].setStyleSheet("text-align: center; font-size: 14px;")
            self._theme_btn.setText("\u2600" if self._theme_is_dark else "\u263E")
        else:
            for key, _glyph, label in self._NAV_ITEMS:
                self._buttons[key].setText(label)
                self._buttons[key].setStyleSheet("")
            self._theme_btn.setText(
                "\u2600  Light" if self._theme_is_dark else "\u263E  Dark"
            )
