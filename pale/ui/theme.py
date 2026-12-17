"""Light and Dark themes matching Pale's Impact + Archivo prototype aesthetic."""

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
    dock_bg: str
    card_bg: str
    subtle_bg: str
    hover_bg: str
    selected_bg: str
    border: str
    strong_border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    hero_text: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_text: str
    action_red: str
    action_red_hover: str
    danger: str
    danger_bg: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str


LIGHT_THEME = ThemeTokens(
    name="light",
    window_bg="#EFEFEF",
    sidebar_bg="#DCDCDC",
    dock_bg="#E2E2E2",
    card_bg="#F7F7F7",
    subtle_bg="#E5E5E5",
    hover_bg="#D5D5D5",
    selected_bg="#CFCFCF",
    border="#D4D4D4",
    strong_border="#B8B8B8",
    text_primary="#1A1A1A",
    text_secondary="#5A5A5A",
    text_muted="#767676",
    hero_text="#5E5E5E",
    accent="#1A1A1A",
    accent_hover="#333333",
    accent_pressed="#000000",
    accent_text="#FFFFFF",
    action_red="#E02020",
    action_red_hover="#B81414",
    danger="#C42B1C",
    danger_bg="#FDE7E9",
    success="#0F7B0F",
    success_bg="#DFF6DD",
    warning="#9D5D00",
    warning_bg="#FFF4CE",
)

DARK_THEME = ThemeTokens(
    name="dark",
    window_bg="#1E1E1E",
    sidebar_bg="#262626",
    dock_bg="#2A2A2A",
    card_bg="#2B2B2B",
    subtle_bg="#323232",
    hover_bg="#383838",
    selected_bg="#404040",
    border="#3A3A3A",
    strong_border="#525252",
    text_primary="#F2F2F2",
    text_secondary="#B8B8B8",
    text_muted="#8A8A8A",
    hero_text="#D8D8D8",
    accent="#F2F2F2",
    accent_hover="#D8D8D8",
    accent_pressed="#FFFFFF",
    accent_text="#1A1A1A",
    action_red="#FF5A5A",
    action_red_hover="#FF7A7A",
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
    """Build stylesheet using Archivo body font, Impact headings, and blended inspectors."""
    return f"""
    QMainWindow, QWidget#MainRoot {{
        background-color: {t.window_bg};
        color: {t.text_primary};
        font-family: "Archivo", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {t.text_primary};
        font-family: "Archivo", "Segoe UI", sans-serif;
    }}

    QFrame#Sidebar {{
        background-color: {t.sidebar_bg};
        border: none;
    }}

    QFrame#Sidebar[collapsed="true"] {{
        background-color: transparent;
        border: none;
    }}

    QFrame#DockBar {{
        background-color: {t.dock_bg};
        border: none;
        border-radius: 2px;
    }}

    QFrame#InspectorPanel {{
        background-color: transparent;
        border: none;
    }}

    QFrame#Card, QGroupBox#Card {{
        background-color: {t.card_bg};
        border: 1px solid {t.border};
        border-radius: 8px;
    }}

    QFrame#SubtleCard {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 6px;
    }}

    QLabel#HeroHeading {{
        font-family: "Impact", "Archivo", sans-serif;
        font-size: 32px;
        font-weight: 400;
        color: {t.hero_text};
        letter-spacing: 0.6px;
    }}

    QLabel#PageTitle {{
        font-family: "Impact", "Archivo", sans-serif;
        font-size: 22px;
        font-weight: 400;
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
        border-radius: 5px;
        padding: 6px 14px;
        font-size: 12px;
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

    QPushButton#GhostButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 4px;
        padding: 5px 8px;
    }}

    QPushButton#GhostButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#NavLink {{
        background-color: transparent;
        border: none;
        padding: 6px 4px;
        text-align: left;
        font-size: 13px;
        font-weight: 400;
        color: {t.text_primary};
    }}

    QPushButton#NavLink:hover {{
        color: {t.accent};
    }}

    QPushButton#NavLink[selected="true"] {{
        font-weight: 600;
    }}

    QPushButton#ActionLink {{
        background-color: transparent;
        border: none;
        padding: 4px 8px;
        font-size: 12px;
        color: {t.text_secondary};
    }}

    QPushButton#ActionLink:hover {{
        color: {t.text_primary};
        text-decoration: underline;
    }}

    QPushButton#ActionLink:disabled {{
        color: {t.text_muted};
    }}

    QPushButton#ActionLinkPrimary {{
        background-color: transparent;
        border: none;
        padding: 4px 8px;
        font-size: 12px;
        font-weight: 600;
        color: {t.action_red};
    }}

    QPushButton#ActionLinkPrimary:hover {{
        color: {t.action_red_hover};
        text-decoration: underline;
    }}

    QPushButton#ActionLinkPrimary:disabled {{
        color: {t.text_muted};
    }}

    QPushButton#ActionLinkApplied {{
        background-color: transparent;
        border: none;
        padding: 4px 8px;
        font-size: 12px;
        font-weight: 600;
        color: {t.success};
    }}

    QPushButton#ActionLinkApplied:hover {{
        text-decoration: underline;
    }}

    QPushButton#IconActionBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 2px 6px;
        font-size: 16px;
        color: {t.text_primary};
    }}

    QPushButton#IconActionBtn:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#IconActionBtn:disabled {{
        color: {t.text_muted};
    }}

    QPushButton#DockToolButton {{
        background-color: transparent;
        border: none;
        border-radius: 6px;
        padding: 6px 8px;
        font-size: 13px;
        color: {t.text_primary};
    }}

    QPushButton#DockToolButton:hover {{
        background-color: transparent;
    }}

    QPushButton#DockToolButton:checked {{
        background-color: transparent;
        border: none;
        font-weight: 600;
    }}

    QPushButton#StyleThumbButton {{
        background-color: transparent;
        border: 2px solid transparent;
        border-radius: 8px;
        padding: 3px;
    }}

    QPushButton#StyleThumbButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#StyleThumbButton:checked {{
        background-color: transparent;
        border: 2px solid {t.accent};
    }}

    QPushButton#SegmentButton {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 5px;
        padding: 5px 12px;
        font-size: 12px;
    }}

    QPushButton#SegmentButton:hover {{
        background-color: {t.hover_bg};
    }}

    QPushButton#SegmentButton:checked {{
        background-color: {t.selected_bg};
        border: 1px solid {t.accent};
        font-weight: 600;
    }}

    QPushButton#IconTile {{
        background-color: {t.subtle_bg};
        border: 1px solid {t.border};
        border-radius: 6px;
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

    QLineEdit, QSpinBox, QComboBox, QFontComboBox {{
        background-color: {t.card_bg};
        color: {t.text_primary};
        border: 1px solid {t.strong_border};
        border-radius: 5px;
        padding: 5px 8px;
        min-height: 24px;
    }}

    QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QFontComboBox:focus {{
        border: 1px solid {t.accent};
    }}

    QLineEdit#InlineFolderText {{
        background-color: transparent;
        border: none;
        padding: 2px 4px;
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
        border: 2px solid {t.window_bg};
        width: 13px;
        height: 13px;
        margin: -5px 0;
        border-radius: 7px;
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}

    QDialog {{
        background-color: {t.window_bg};
        color: {t.text_primary};
    }}
    """


def apply_theme(app: QApplication, window: QWidget | None, theme_name: str) -> ThemeTokens:
    """Apply Light or Dark theme stylesheet and native Windows 11 titlebar theme."""
    tokens = get_theme_tokens(theme_name)
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(tokens.window_bg))
    pal.setColor(QPalette.ColorRole.Base, QColor(tokens.card_bg))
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
