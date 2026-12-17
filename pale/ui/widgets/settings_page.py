"""Application settings and Windows Shell maintenance page."""

from __future__ import annotations

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pale import APP_VERSION
from pale.config.paths import AppPaths, resource_path
from pale.ui.widgets.qt_image import render_brand_logo_pixmap


class SettingsPage(QWidget):
    """Spacious Settings view for theme, persistent storage paths, shell refresh, and cleanup."""

    theme_selected = Signal(str)
    shell_refresh_requested = Signal()
    cleanup_icons_requested = Signal()

    def __init__(self, paths: AppPaths, current_theme: str = "light", parent=None) -> None:
        super().__init__(parent)
        self._paths = paths

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 12)
        root.setSpacing(18)

        # Appearance card
        theme_card = QFrame()
        theme_card.setObjectName("Card")
        tl = QHBoxLayout(theme_card)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.setSpacing(12)

        t_info = QVBoxLayout()
        t_info.setSpacing(4)
        t_head = QLabel("Appearance")
        t_head.setObjectName("SectionTitle")
        t_sub = QLabel("Choose between Light and Dark themes.")
        t_sub.setObjectName("MutedText")
        t_info.addWidget(t_head)
        t_info.addWidget(t_sub)
        tl.addLayout(t_info, 1)

        self._light_btn = QPushButton("Light")
        self._light_btn.setObjectName("SegmentButton")
        self._light_btn.setCheckable(True)
        self._light_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._light_btn.clicked.connect(lambda: self.theme_selected.emit("light"))
        tl.addWidget(self._light_btn)

        self._dark_btn = QPushButton("Dark")
        self._dark_btn.setObjectName("SegmentButton")
        self._dark_btn.setCheckable(True)
        self._dark_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dark_btn.clicked.connect(lambda: self.theme_selected.emit("dark"))
        tl.addWidget(self._dark_btn)
        root.addWidget(theme_card)

        # Storage card
        storage_card = QFrame()
        storage_card.setObjectName("Card")
        sl = QVBoxLayout(storage_card)
        sl.setContentsMargins(20, 18, 20, 18)
        sl.setSpacing(14)

        s_head = QLabel("Storage & Maintenance")
        s_head.setObjectName("SectionTitle")
        sl.addWidget(s_head)

        path_row = QHBoxLayout()
        path_row.setSpacing(12)
        path_lbl = QLabel(f"Data directory: {self._paths.base_dir}")
        path_lbl.setObjectName("MutedText")
        path_lbl.setWordWrap(True)
        path_row.addWidget(path_lbl, 1)

        open_data_btn = QPushButton("Open Data Folder")
        open_data_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_data_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._paths.base_dir)))
        )
        path_row.addWidget(open_data_btn)
        sl.addLayout(path_row)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)
        refresh_shell_btn = QPushButton("Refresh Windows Shell Icons")
        refresh_shell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_shell_btn.clicked.connect(self.shell_refresh_requested.emit)
        actions_row.addWidget(refresh_shell_btn)

        cleanup_btn = QPushButton("Clean Up Unused Icons")
        cleanup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cleanup_btn.clicked.connect(self.cleanup_icons_requested.emit)
        actions_row.addWidget(cleanup_btn)

        open_log_btn = QPushButton("Open Log Folder")
        open_log_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_log_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._paths.logs_dir)))
        )
        actions_row.addWidget(open_log_btn)
        actions_row.addStretch()
        sl.addLayout(actions_row)
        root.addWidget(storage_card)

        # About card
        about_card = QFrame()
        about_card.setObjectName("Card")
        al = QHBoxLayout(about_card)
        al.setContentsMargins(20, 18, 20, 18)
        al.setSpacing(16)

        logo_lbl = QLabel()
        logo_lbl.setFixedSize(40, 40)
        logo_svg = resource_path("assets/pale_logo.svg")
        if logo_svg.exists():
            logo_lbl.setPixmap(render_brand_logo_pixmap(logo_svg, size=40))
        al.addWidget(logo_lbl, alignment=Qt.AlignmentFlag.AlignTop)

        about_text = QVBoxLayout()
        about_text.setSpacing(6)
        a_head = QLabel(f"Pale v{APP_VERSION}")
        a_head.setObjectName("SectionTitle")
        a_body = QLabel(
            "Customizes Windows folders safely using per-folder desktop.ini files and "
            "persistent multi-resolution .ico assets without modifying system files or requiring administrator rights."
        )
        a_body.setObjectName("MutedText")
        a_body.setWordWrap(True)
        about_text.addWidget(a_head)
        about_text.addWidget(a_body)
        al.addLayout(about_text, 1)
        root.addWidget(about_card)

        root.addStretch()
        self.set_theme_name(current_theme)

    def set_theme_name(self, theme_name: str) -> None:
        self._light_btn.setChecked(theme_name == "light")
        self._dark_btn.setChecked(theme_name == "dark")
