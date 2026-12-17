"""Application settings, cache metrics, storage optimization, and updated About info."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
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
from pale.core.models import StorageStats, format_bytes


def _render_wordmark(svg_path: Path, width: int = 96, height: int = 48) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_path.read_bytes()))
    qimg = QImage(width * 2, height * 2, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    default_sz = renderer.defaultSize()
    if default_sz.width() > 0 and default_sz.height() > 0:
        scale = min((width * 2) / default_sz.width(), (height * 2) / default_sz.height())
        dw = default_sz.width() * scale
        dh = default_sz.height() * scale
        target = QRectF(((width * 2) - dw) / 2.0, ((height * 2) - dh) / 2.0, dw, dh)
    else:
        target = QRectF(0, 0, width * 2, height * 2)
    renderer.render(p, target)
    p.end()
    return QPixmap.fromImage(qimg).scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class SettingsPage(QWidget):
    """Settings view for theme, live cache/storage metrics, optimization, and About Pale."""

    theme_selected = Signal(str)
    shell_refresh_requested = Signal()
    cleanup_icons_requested = Signal()

    def __init__(self, paths: AppPaths, current_theme: str = "light", parent=None) -> None:
        super().__init__(parent)
        self._paths = paths

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 12)
        root.setSpacing(16)

        # Appearance card
        theme_card = QFrame()
        theme_card.setObjectName("Card")
        tl = QHBoxLayout(theme_card)
        tl.setContentsMargins(20, 16, 20, 16)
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

        # Storage & Cache Maintenance card
        storage_card = QFrame()
        storage_card.setObjectName("Card")
        sl = QVBoxLayout(storage_card)
        sl.setContentsMargins(20, 16, 20, 16)
        sl.setSpacing(12)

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

        self._storage_stats_lbl = QLabel("Calculating storage usage...")
        self._storage_stats_lbl.setObjectName("MutedText")
        self._storage_stats_lbl.setWordWrap(True)
        sl.addWidget(self._storage_stats_lbl)

        self._optimize_status_lbl = QLabel("")
        self._optimize_status_lbl.setObjectName("MutedText")
        self._optimize_status_lbl.setVisible(False)
        sl.addWidget(self._optimize_status_lbl)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)
        refresh_shell_btn = QPushButton("Refresh Windows Shell Icons")
        refresh_shell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_shell_btn.clicked.connect(self.shell_refresh_requested.emit)
        actions_row.addWidget(refresh_shell_btn)

        self._clear_cache_btn = QPushButton("Clear Cache & Optimize")
        self._clear_cache_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_cache_btn.clicked.connect(self.cleanup_icons_requested.emit)
        actions_row.addWidget(self._clear_cache_btn)

        open_log_btn = QPushButton("Open Log Folder")
        open_log_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_log_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._paths.logs_dir)))
        )
        actions_row.addWidget(open_log_btn)
        actions_row.addStretch()
        sl.addLayout(actions_row)
        root.addWidget(storage_card)

        # About card (uses updated pale_wordmark.svg & v2.0.0 description)
        about_card = QFrame()
        about_card.setObjectName("Card")
        al = QHBoxLayout(about_card)
        al.setContentsMargins(20, 16, 20, 16)
        al.setSpacing(16)

        logo_lbl = QLabel()
        logo_lbl.setFixedSize(96, 48)
        wordmark_svg = resource_path("assets/pale_wordmark.svg")
        if wordmark_svg.exists():
            logo_lbl.setPixmap(_render_wordmark(wordmark_svg, 96, 48))
        al.addWidget(logo_lbl, alignment=Qt.AlignmentFlag.AlignTop)

        about_text = QVBoxLayout()
        about_text.setSpacing(6)
        a_head = QLabel(f"Pale v{APP_VERSION}")
        a_head.setObjectName("SectionTitle")
        a_body = QLabel(
            "Customize Windows folders visually with a drag-and-drop preview stage, "
            "4 folder styles, continuous color spectrum, custom text overlays with bundled "
            "royalty-free fonts, vector badges, and reusable presets — stored safely per folder "
            "via desktop.ini without modifying system files or requiring admin privileges."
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

    def update_storage_stats(self, stats: StorageStats, status_note: str = "") -> None:
        unused_part = (
            f" ({stats.unused_icons_count} unused: {format_bytes(stats.unused_icons_bytes)})"
            if stats.unused_icons_count > 0
            else " (all active)"
        )
        self._storage_stats_lbl.setText(
            f"Total used: {format_bytes(stats.total_bytes)}  •  "
            f"Icon cache: {format_bytes(stats.icons_bytes)} across {stats.icons_count} file(s){unused_part}  •  "
            f"Backups: {format_bytes(stats.backups_bytes)} ({stats.backups_count})  •  "
            f"Database & logs: {format_bytes(stats.db_logs_bytes)}"
        )
        if status_note:
            self._optimize_status_lbl.setText(status_note)
            self._optimize_status_lbl.setVisible(True)
        else:
            self._optimize_status_lbl.setVisible(False)
