"""Windows 11 Fluent Design Light and Dark themes, palette tokens, and QSS."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from pale.windows.shell_notify import set_dark_titlebar


@dataclass(frozen=True)
class ThemeTokens:
    name: str
    window_bg: str
    sidebar_bg: str
    card_bg: str
    subtle_bg: str
    hover_bg: str
    selected_bg: str
    border: str
    strong_border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_text: str
    danger: str
    danger_bg: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str


LIGHT_THEME = ThemeTokens(
    name="light",
    window_bg="#F3F3F3",
    sidebar_bg="#ECECEC",
    card_bg="#FFFFFF",
    subtle_bg="#F8F8F8",
    hover_bg="#EAEAEA",
    selected_bg="#E5F1FB",
    border="#E3E3E3",
    strong_border="#C9C9C9",
    text_primary="#1A1A1A",
    text_secondary="#5C5C5C",
    text_muted="#7A7A7A",
    accent="#0067C0",
    accent_hover="#005A9E",
    accent_pressed="#004C87",
    accent_text="#FFFFFF",
    danger="#C42B1C",
    danger_bg="#FDE7E9",
    success="#0F7B0F",
    success_bg="#DFF6DD",
    warning="#9D5D00",
    warning_bg="#FFF4CE",
)

DARK_THEME = ThemeTokens(
    name="dark",
    window_bg="#202020",
    sidebar_bg="#1B1B1B",
    card_bg="#2B2B2B",
    subtle_bg="#252525",
    hover_bg="#353535",
    selected_bg="#223A4F",
    border="#383838",
    strong_border="#505050",
    text_primary="#F5F5F5",
    text_secondary="#B5B5B5",
    text_muted="#8A8A8A",
    accent="#60CDFF",
    accent_hover="#74D4FF",
    accent_pressed="#4BBCEB",
    accent_text="#101820",
    danger="#FF99A4",
    danger_bg="#442726",
    success="#6CCB5F",
    success_bg="#1F3B22",
    warning="#FCE100",
    warning_bg="#433519",
)


def get_theme_tokens(theme_name: str) -> ThemeTokens:
    return DARK_THEME if theme_name == "dark" else LIGHT_THEME


def build_stylesheet(t: ThemeTokens) -> str:
    """Build a crisp, minimal Windows 11 Fluent QSS stylesheet."""
    return f"""
    QMainWindow, QWidget#MainRoot {{
        background-color: {t.window_bg};
        color: {t.text_primary};
        font-family: "Segoe UI Variable", "Segoe UI", system-ui, sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {t.text_primary};
        font-family: "Segoe UI Variable", "Segoe UI", system-ui, sans-serif;
    }}

    QFrame#Sidebar {{
        background-color: {t.sidebar_bg};
        border-right: 1px solid {t.border};
    }}

    QFrame#Card, QGroupBox#Card {{
        background-color: {t.card_bg};
        border: 1px solid {t.border};
        border-radius: 10px;
    }}

    QFrame#SubtleCard {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 8px;
    }}

    QLabel#PageTitle {{
        font-size: 20px;
        font-weight: 600;
        color: {t.text_primary};
    }}

    QLabel#SectionTitle {{
        font-size: 13px;
        font-weight: 600;
        color: {t.text_primary};
    }}

    QLabel#MutedText {{
        color: {t.text_secondary};
        font-size: 12px;
    }}

    QLabel#StatusPillActive {{
        background-color: {t.success_bg};
        color: {t.success};
        border-radius: 10px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#StatusPillRestored {{
        background-color: {t.subtle_bg};
        color: {t.text_secondary};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#StatusPillMissing {{
        background-color: {t.warning_bg};
        color: {t.warning};
        border-radius: 10px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton {{
        background-color: {t.card_bg};
        color: {t.text_primary};
        border: 1px solid {t.strong_border};
        border-radius: 6px;
        padding: 6px 14px;
        font-size: 13px;
        font-weight: 500;
    }}

    QPushButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton:pressed {{
        background-color: {t.subtle_bg};
    }}

    QPushButton:disabled {{
        color: {t.text_muted};
        background-color: {t.subtle_bg};
        border-color: {t.border};
    }}

    QPushButton#PrimaryButton {{
        background-color: {t.accent};
        color: {t.accent_text};
        border: 1px solid {t.accent};
        font-weight: 600;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: {t.accent_hover};
        border-color: {t.accent_hover};
    }}

    QPushButton#PrimaryButton:pressed {{
        background-color: {t.accent_pressed};
    }}

    QPushButton#PrimaryButton:disabled {{
        background-color: {t.subtle_bg};
        color: {t.text_muted};
        border-color: {t.border};
    }}

    QPushButton#GhostButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 6px 10px;
    }}

    QPushButton#GhostButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#NavButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 8px 10px;
        text-align: left;
        font-weight: 500;
    }}

    QPushButton#NavButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#NavButton[selected="true"] {{
        background-color: {t.selected_bg};
        color: {t.accent};
        font-weight: 600;
        border-left: 3px solid {t.accent};
    }}

    QPushButton#SegmentButton {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 6px;
        padding: 5px 10px;
        font-size: 12px;
    }}

    QPushButton#SegmentButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#SegmentButton:checked {{
        background-color: {t.selected_bg};
        color: {t.accent};
        border: 1px solid {t.accent};
        font-weight: 600;
    }}

    QPushButton#IconTile {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 8px;
        padding: 4px;
    }}

    QPushButton#IconTile:hover {{
        background-color: {t.hover_bg};
        border-color: {t.strong_border};
    }}

    QPushButton#IconTile:checked {{
        background-color: {t.selected_bg};
        border: 2px solid {t.accent};
    }}

    QLineEdit, QSpinBox, QComboBox {{
        background-color: {t.subtle_bg};
        color: {t.text_primary};
        border: 1px solid {t.strong_border};
        border-radius: 6px;
        padding: 5px 8px;
        min-height: 22px;
    }}

    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 1px solid {t.accent};
        background-color: {t.card_bg};
    }}

    QListWidget, QTreeView {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 8px;
        outline: none;
        padding: 4px;
    }}

    QListWidget::item, QTreeView::item {{
        padding: 5px 6px;
        border-radius: 5px;
    }}

    QListWidget::item:hover, QTreeView::item:hover {{
        background-color: {t.hover_bg};
    }}

    QListWidget::item:selected, QTreeView::item:selected {{
        background-color: {t.selected_bg};
        color: {t.text_primary};
    }}

    QSlider::groove:horizontal {{
        height: 4px;
        background: {t.border};
        border-radius: 2px;
    }}

    QSlider::sub-page:horizontal {{
        background: {t.accent};
        border-radius: 2px;
    }}

    QSlider::handle:horizontal {{
        background: {t.accent};
        border: 2px solid {t.card_bg};
        width: 14px;
        height: 14px;
        margin: -6px 0;
        border-radius: 8px;
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {t.strong_border};
        border-radius: 4px;
        min-height: 24px;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {t.strong_border};
        border-radius: 4px;
        min-width: 24px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QSplitter::handle {{
        background-color: {t.border};
        width: 1px;
    }}

    QFrame#ToastBanner {{
        background-color: {t.card_bg};
        border: 1px solid {t.accent};
        border-radius: 8px;
    }}
    """


def apply_theme(app: QApplication, window: QWidget | None, theme_name: str) -> ThemeTokens:
    """Apply Fluent Light or Dark stylesheet and native Windows 11 titlebar theme."""
    tokens = get_theme_tokens(theme_name)
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(tokens.window_bg))
    pal.setColor(QPalette.ColorRole.Base, QColor(tokens.subtle_bg))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(tokens.text_primary))
    pal.setColor(QPalette.ColorRole.Text, QColor(tokens.text_primary))
    pal.setColor(QPalette.ColorRole.Button, QColor(tokens.card_bg))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(tokens.text_primary))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(tokens.accent))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(tokens.accent_text))
    app.setPalette(pal)
    app.setStyleSheet(build_stylesheet(tokens))

    if window is not None:
        try:
            set_dark_titlebar(int(window.winId()), tokens.name == "dark")
        except Exception:
            pass
    return tokens
