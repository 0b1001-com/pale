"""Main Customize workspace: Preview drop stage, 4 folder styles, inline text, bottom dock, and right inspector."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pale.config.palettes import DEFAULT_FOLDER_COLOR, hex_to_rgb
from pale.config.paths import resource_path
from pale.core.models import FOLDER_STYLES, CustomizationSpec, IconMode
from pale.core.validators import validate_folder_target
from pale.icons.folder_renderer import render_folder_image
from pale.icons.library import IconLibrary
from pale.ui.widgets.color_panel import ColorPanel
from pale.ui.widgets.icon_panel import IconPanel
from pale.ui.widgets.presets_panel import PresetsPanel
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap, svg_to_qicon
from pale.ui.widgets.text_panel import TextPanel

_PRESETS_FLOWER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#E01B4C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 4.5a3 3 0 0 1 5.2 2 3 3 0 0 1 2 5.2 3 3 0 0 1-2 5.2 3 3 0 0 1-5.2 2 3 3 0 0 1-5.2-2 3 3 0 0 1-2-5.2 3 3 0 0 1 2-5.2 3 3 0 0 1 5.2-2z"/>
  <circle cx="12" cy="12" r="2.6"/>
</svg>"""

_STYLE_THUMB_DEFAULTS: dict[str, str] = {
    "tilted": "#F7B500",
    "classic": "#F9C73D",
    "soft": "#9BC2E6",
    "solid": "#2672BA",
}


class _DropPreviewStage(QFrame):
    """Drop-enabled preview stage accepting local folders from File Explorer."""

    folders_dropped = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)

    def _set_hover(self, active: bool) -> None:
        if active:
            self.setStyleSheet(
                "_DropPreviewStage { border: 2px dashed #800000; border-radius: 10px; background-color: rgba(128, 0, 0, 0.04); }"
            )
        else:
            self.setStyleSheet("")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self._set_hover(True)
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_hover(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_hover(False)
        if not event.mimeData().hasUrls():
            event.ignore()
            return
        dropped = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if dropped:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.folders_dropped.emit(dropped)
        else:
            event.ignore()


def _make_color_swatch_icon(color_hex: str, size: int = 24) -> QIcon:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, g, b = hex_to_rgb(color_hex)
    draw.rounded_rectangle([1, 1, size - 2, size - 2], radius=3, fill=(r, g, b, 255))
    return QIcon(pil_to_qpixmap(img))


def _make_text_glyph_icon(size: int = 24, color_hex: str = "#555555") -> QIcon:
    qimg = QImage(size, size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    font = QFont("Bahnschrift Condensed", int(round(size * 0.78)))
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor(color_hex))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, "A")
    p.end()
    return QIcon(QPixmap.fromImage(qimg))


def _make_flower_icon(size: int = 24) -> QIcon:
    renderer = QSvgRenderer(QByteArray(_PRESETS_FLOWER_SVG.encode("utf-8")))
    qimg = QImage(size, size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(p, QRectF(0, 0, size, size))
    p.end()
    return QIcon(QPixmap.fromImage(qimg))


class _DockToolButton(QPushButton):
    """Vertical icon-above-label button inside the bottom tool dock."""

    def __init__(self, label: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("DockToolButton")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(76, 62)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 6, 4, 5)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._icon_lbl = QLabel()
        self._icon_lbl.setFixedSize(26, 26)
        self._icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self._icon_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        self._text_lbl = QLabel(label)
        self._text_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._text_lbl.setStyleSheet("font-size: 12px; background: transparent;")
        self._text_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self._text_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

    def set_icon_pixmap(self, icon: QIcon) -> None:
        self._icon_lbl.setPixmap(icon.pixmap(24, 24))


class CustomizeWorkspace(QWidget):
    """Center preview + 4 folder styles + bottom 4-tool dock + contextual right inspector."""

    folders_changed = Signal(list)
    status_message = Signal(str, bool)
    apply_requested = Signal()
    restore_requested = Signal()
    save_preset_requested = Signal()
    undo_requested = Signal()
    redo_requested = Signal()
    custom_colors_changed = Signal(list)

    def __init__(
        self,
        library: IconLibrary,
        initial_dir: str = "",
        custom_colors: list[str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._library = library
        self._selected_paths: list[Path] = []
        self._last_browse_dir = initial_dir or str(Path.home())
        self._folder_style = "tilted"
        self._active_tool = "color"
        self._syncing_text = False

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(30)
        self._debounce.timeout.connect(self._render_preview_now)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 4, 20, 16)
        outer.setSpacing(20)

        # Left/Center Column: Preview Stage + Bottom 4-Tool Dock
        center_col = QVBoxLayout()
        center_col.setSpacing(12)

        # Preview header ("Preview" on left, Undo/Redo on right)
        preview_top = QHBoxLayout()
        preview_top.setContentsMargins(4, 0, 4, 0)
        lbl_preview = QLabel("Preview")
        lbl_preview.setStyleSheet("font-size: 14px; font-weight: 500;")
        preview_top.addWidget(lbl_preview)
        preview_top.addStretch()

        self._undo_btn = QPushButton("\u21B6")
        self._undo_btn.setObjectName("IconActionBtn")
        self._undo_btn.setToolTip("Undo (Ctrl+Z)")
        self._undo_btn.setVisible(False)
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self.undo_requested.emit)
        preview_top.addWidget(self._undo_btn)

        self._redo_btn = QPushButton("\u21B7")
        self._redo_btn.setObjectName("IconActionBtn")
        self._redo_btn.setToolTip("Redo (Ctrl+Y)")
        self._redo_btn.setVisible(False)
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self.redo_requested.emit)
        preview_top.addWidget(self._redo_btn)
        center_col.addLayout(preview_top)

        # Main Drop Preview Stage + 4 vertical folder style icons on the right
        self._stage = _DropPreviewStage(self)
        self._stage.folders_dropped.connect(self.add_folders)
        stage_layout = QHBoxLayout(self._stage)
        stage_layout.setContentsMargins(12, 8, 8, 8)
        stage_layout.setSpacing(12)

        # Center content stack: Page 0 = Empty Prompt, Page 1 = Active Folder Preview
        self._stage_stack = QStackedWidget()

        # Empty drop prompt page (Screenshot 1)
        empty_page = QWidget()
        empty_l = QVBoxLayout(empty_page)
        empty_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_drop_btn = QPushButton("[ drag folder here from file explorer ]")
        self._empty_drop_btn.setObjectName("ActionLink")
        self._empty_drop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._empty_drop_btn.setToolTip("Drag folders from File Explorer or click to browse")
        self._empty_drop_btn.clicked.connect(self.open_add_dialog)
        empty_l.addWidget(self._empty_drop_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self._stage_stack.addWidget(empty_page)

        # Active folder preview page (Screenshots 2 & 3)
        loaded_page = QWidget()
        loaded_l = QVBoxLayout(loaded_page)
        loaded_l.setContentsMargins(0, 4, 0, 4)
        loaded_l.setSpacing(8)
        loaded_l.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Subtle selected folder badge + add/clear controls
        target_row = QHBoxLayout()
        target_row.setSpacing(6)
        target_row.addStretch()
        self._target_lbl = QLabel("")
        self._target_lbl.setObjectName("MutedText")
        target_row.addWidget(self._target_lbl)

        self._add_more_btn = QPushButton("+ Add")
        self._add_more_btn.setObjectName("ActionLink")
        self._add_more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_more_btn.clicked.connect(self.open_add_dialog)
        target_row.addWidget(self._add_more_btn)

        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setObjectName("ActionLink")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.clicked.connect(self.clear_folders)
        target_row.addWidget(self._clear_btn)
        target_row.addStretch()
        loaded_l.addLayout(target_row)

        # Folder image + inline editable text overlay stacked cleanly in a grid cell
        preview_box = QWidget()
        preview_box.setFixedSize(220, 220)
        preview_grid = QGridLayout(preview_box)
        preview_grid.setContentsMargins(0, 0, 0, 0)

        self._preview_lbl = QLabel()
        self._preview_lbl.setFixedSize(220, 220)
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_grid.addWidget(self._preview_lbl, 0, 0)

        self._inline_text_edit = QLineEdit()
        self._inline_text_edit.setObjectName("InlineFolderText")
        self._inline_text_edit.setPlaceholderText("edit text")
        self._inline_text_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._inline_text_edit.setFixedWidth(164)
        self._inline_text_edit.setVisible(False)
        self._inline_text_edit.textEdited.connect(self._on_inline_text_edited)
        preview_grid.addWidget(
            self._inline_text_edit,
            0,
            0,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        # Push inline input slightly down to sit squarely on the folder's front flap
        preview_grid.setContentsMargins(0, 28, 0, 0)

        loaded_l.addWidget(preview_box, alignment=Qt.AlignmentFlag.AlignCenter)

        # Bracketed action links underneath folder preview
        actions_row = QHBoxLayout()
        actions_row.setSpacing(18)
        actions_row.addStretch()

        self._restore_btn = QPushButton("[ restore original ]")
        self._restore_btn.setObjectName("ActionLink")
        self._restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._restore_btn.clicked.connect(self.restore_requested.emit)
        actions_row.addWidget(self._restore_btn)

        self._apply_btn = QPushButton("[ apply to folder ]")
        self._apply_btn.setObjectName("ActionLinkPrimary")
        self._apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_btn.clicked.connect(self.apply_requested.emit)
        actions_row.addWidget(self._apply_btn)

        self._save_preset_btn = QPushButton("[ save as preset ]")
        self._save_preset_btn.setObjectName("ActionLink")
        self._save_preset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_preset_btn.clicked.connect(self.save_preset_requested.emit)
        actions_row.addWidget(self._save_preset_btn)

        actions_row.addStretch()
        loaded_l.addLayout(actions_row)

        self._stage_stack.addWidget(loaded_page)
        stage_layout.addWidget(self._stage_stack, 1)

        # Right vertical column of 4 folder styles
        styles_col = QVBoxLayout()
        styles_col.setSpacing(8)
        styles_col.addStretch()
        self._style_buttons: dict[str, QPushButton] = {}
        for style_key in FOLDER_STYLES:
            btn = QPushButton()
            btn.setObjectName("StyleThumbButton")
            btn.setFixedSize(44, 40)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(f"Folder style: {style_key.capitalize()}")
            btn.setIconSize(QSize(32, 32))
            btn.clicked.connect(lambda _c=False, sk=style_key: self.set_folder_style(sk))
            self._style_buttons[style_key] = btn
            styles_col.addWidget(btn)
        styles_col.addStretch()
        stage_layout.addLayout(styles_col)

        center_col.addWidget(self._stage, 1)

        # Bottom 4-tool dock bar (Color, Text, Icon, Presets)
        dock_wrap = QHBoxLayout()
        dock_wrap.addStretch()
        self._dock_bar = QFrame()
        self._dock_bar.setObjectName("DockBar")
        dock_l = QHBoxLayout(self._dock_bar)
        dock_l.setContentsMargins(16, 6, 16, 6)
        dock_l.setSpacing(14)

        self._dock_buttons: dict[str, _DockToolButton] = {}
        for key, title in (
            ("color", "Color"),
            ("text", "Text"),
            ("icon", "Icon"),
            ("presets", "Presets"),
        ):
            db = _DockToolButton(title, self._dock_bar)
            db.clicked.connect(lambda _c=False, k=key: self.set_active_tool(k))
            self._dock_buttons[key] = db
            dock_l.addWidget(db)

        dock_wrap.addWidget(self._dock_bar)
        dock_wrap.addStretch()
        center_col.addLayout(dock_wrap)

        outer.addLayout(center_col, 1)

        # Right Contextual Inspector Stack (hidden when no folders are selected)
        self._inspector_wrap = QWidget()
        self._inspector_wrap.setFixedWidth(258)
        insp_layout = QVBoxLayout(self._inspector_wrap)
        insp_layout.setContentsMargins(0, 26, 0, 0)
        insp_layout.setSpacing(0)

        self._inspector_stack = QStackedWidget()

        self.color_panel = ColorPanel(
            initial_color=DEFAULT_FOLDER_COLOR,
            custom_colors=custom_colors,
        )
        self.color_panel.color_changed.connect(self._on_color_changed)
        self.color_panel.custom_colors_changed.connect(self.custom_colors_changed.emit)
        self._inspector_stack.addWidget(self.color_panel)

        self.text_panel = TextPanel()
        self.text_panel.text_changed.connect(self._on_text_panel_changed)
        self.text_panel.remove_text_requested.connect(self._on_remove_text)
        self._inspector_stack.addWidget(self.text_panel)

        self.icon_panel = IconPanel(self._library)
        self.icon_panel.spec_changed.connect(self._schedule_preview)
        self._inspector_stack.addWidget(self.icon_panel)

        self.presets_panel = PresetsPanel(self._library)
        self.presets_panel.save_current_requested.connect(self.save_preset_requested.emit)
        self._inspector_stack.addWidget(self.presets_panel)

        insp_layout.addWidget(self._inspector_stack)
        insp_layout.addStretch()
        self._inspector_wrap.setVisible(False)
        outer.addWidget(self._inspector_wrap)

        self._refresh_dock_icons()
        self._refresh_style_thumbnails()
        self.set_folder_style("tilted", emit=False)
        self._sync_dock_selection()

    def _refresh_dock_icons(self, text_icon_hex: str = "#555555") -> None:
        self._dock_buttons["color"].set_icon_pixmap(
            _make_color_swatch_icon(self.color_panel.current_color(), 24)
        )
        self._dock_buttons["text"].set_icon_pixmap(_make_text_glyph_icon(24, text_icon_hex))
        bolt_svg = resource_path("assets/icons/bolt.svg")
        if bolt_svg.exists():
            self._dock_buttons["icon"].set_icon_pixmap(svg_to_qicon(bolt_svg, 24, "#F5B800"))
        self._dock_buttons["presets"].set_icon_pixmap(_make_flower_icon(24))

    def set_theme_icon_color(self, hex_color: str) -> None:
        self.icon_panel.set_theme_icon_color(hex_color)
        self._refresh_dock_icons(text_icon_hex=hex_color)

    def _refresh_style_thumbnails(self) -> None:
        for style_key, btn in self._style_buttons.items():
            thumb_spec = CustomizationSpec(
                color_hex=_STYLE_THUMB_DEFAULTS[style_key],
                mode=IconMode.COLOR_ONLY,
                folder_style=style_key,
            )
            img = render_folder_image(thumb_spec, size=64, library=self._library)
            btn.setIcon(QIcon(pil_to_qpixmap(img)))

    def set_folder_style(self, style_key: str, emit: bool = True) -> None:
        if style_key not in FOLDER_STYLES:
            style_key = "tilted"
        self._folder_style = style_key
        for sk, btn in self._style_buttons.items():
            btn.setChecked(sk == style_key)
        if emit:
            self._schedule_preview()

    def set_active_tool(self, tool_key: str) -> None:
        mapping = {"color": 0, "text": 1, "icon": 2, "presets": 3}
        if tool_key not in mapping:
            return
        self._active_tool = tool_key
        self._inspector_stack.setCurrentIndex(mapping[tool_key])
        self._sync_dock_selection()
        if self._selected_paths:
            self._inspector_wrap.setVisible(True)
        self._update_inline_text_visibility()
        self._render_preview_now()

    def _sync_dock_selection(self) -> None:
        for k, btn in self._dock_buttons.items():
            btn.setChecked(bool(self._selected_paths) and k == self._active_tool)

    def _update_inline_text_visibility(self) -> None:
        show_inline = bool(self._selected_paths) and self._active_tool == "text"
        self._inline_text_edit.setVisible(show_inline)
        if show_inline:
            self._sync_inline_font_style()

    def _sync_inline_font_style(self) -> None:
        tv = self.text_panel.values()
        px_size = max(11, int(round((tv["text_size"] / 16.0) * 18)))
        weight = "bold" if tv["text_bold"] else "normal"
        color = tv["text_color_hex"] or "#333333"
        self._inline_text_edit.setStyleSheet(
            f"QLineEdit#InlineFolderText {{"
            f"  background: transparent; border: none;"
            f"  font-family: '{tv['text_font']}'; font-size: {px_size}px; font-weight: {weight};"
            f"  color: {color};"
            f"}}"
        )

    def _on_color_changed(self, hex_code: str) -> None:
        self._dock_buttons["color"].set_icon_pixmap(_make_color_swatch_icon(hex_code, 24))
        self._schedule_preview()

    def _on_inline_text_edited(self, text: str) -> None:
        if self._syncing_text:
            return
        self._syncing_text = True
        try:
            self.text_panel.set_text_content(text, emit=False)
        finally:
            self._syncing_text = False
        self._schedule_preview()

    def _on_text_panel_changed(self) -> None:
        if self._syncing_text:
            return
        tv = self.text_panel.values()
        self._syncing_text = True
        try:
            if self._inline_text_edit.text() != tv["text_content"]:
                self._inline_text_edit.setText(tv["text_content"])
        finally:
            self._syncing_text = False
        self._sync_inline_font_style()
        self._schedule_preview()

    def _on_remove_text(self) -> None:
        self._syncing_text = True
        try:
            self._inline_text_edit.setText("")
        finally:
            self._syncing_text = False
        self._render_preview_now()

    def _schedule_preview(self) -> None:
        self._debounce.start()

    def _render_preview_now(self) -> None:
        if not self._selected_paths:
            return
        spec = self.current_spec()
        # Hide baked text when inline editor overlay is active so user never sees doubled text
        if self._active_tool == "text":
            preview_spec = CustomizationSpec.from_dict({**spec.to_dict(), "text_content": ""})
        else:
            preview_spec = spec
        img = render_folder_image(preview_spec, size=320, library=self._library)
        self._preview_lbl.setPixmap(scaled_pixmap(pil_to_qpixmap(img), 214))

    def current_spec(self) -> CustomizationSpec:
        iv = self.icon_panel.values()
        tv = self.text_panel.values()
        return CustomizationSpec(
            color_hex=self.color_panel.current_color(),
            mode=iv["mode"],
            folder_style=self._folder_style,
            icon_source=iv["icon_source"],
            builtin_icon_id=iv["builtin_icon_id"],
            scale=iv["scale"],
            padding=iv["padding"],
            offset_x=iv["offset_x"],
            offset_y=iv["offset_y"],
            tint_mode=iv["tint_mode"],
            tint_color_hex=iv["tint_color_hex"],
            text_content=tv["text_content"],
            text_font=tv["text_font"],
            text_size=tv["text_size"],
            text_color_hex=tv["text_color_hex"],
            text_bold=tv["text_bold"],
            text_offset_x=tv["text_offset_x"],
            text_offset_y=tv["text_offset_y"],
        )

    def load_spec(self, spec: CustomizationSpec) -> None:
        self.color_panel.set_color(spec.color_hex, emit=False)
        self._dock_buttons["color"].set_icon_pixmap(_make_color_swatch_icon(spec.color_hex, 24))
        self.set_folder_style(spec.folder_style, emit=False)
        self.icon_panel.load_values(
            mode=spec.mode,
            builtin_icon_id=spec.builtin_icon_id,
            icon_source=spec.icon_source,
            scale=spec.scale,
            padding=spec.padding,
            offset_x=spec.offset_x,
            offset_y=spec.offset_y,
            tint_mode=spec.tint_mode,
            tint_color_hex=spec.tint_color_hex,
        )
        self.text_panel.load_values(
            text_content=spec.text_content,
            text_font=spec.text_font,
            text_size=spec.text_size,
            text_color_hex=spec.text_color_hex,
            text_bold=spec.text_bold,
            text_offset_y=spec.text_offset_y,
        )
        self._syncing_text = True
        try:
            self._inline_text_edit.setText(spec.text_content)
        finally:
            self._syncing_text = False
        self._sync_inline_font_style()
        self._render_preview_now()

    def selected_folders(self) -> list[Path]:
        return list(self._selected_paths)

    def last_browse_dir(self) -> str:
        return self._last_browse_dir

    def open_add_dialog(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select Folder to Customize",
            self._last_browse_dir,
        )
        if chosen:
            p = Path(chosen)
            self._last_browse_dir = str(p.parent if p.parent.exists() else p)
            self.add_folders([p])

    def add_folders(self, paths: list[Path]) -> int:
        was_empty = len(self._selected_paths) == 0
        added = 0
        rejected: list[str] = []
        existing = {str(p.resolve()).lower() for p in self._selected_paths}

        for raw in paths:
            res = validate_folder_target(raw)
            if not res.valid:
                rejected.append(f"{raw.name or raw}: {res.reason}")
                continue
            resolved = raw.resolve()
            key = str(resolved).lower()
            if key not in existing:
                existing.add(key)
                self._selected_paths.append(resolved)
                added += 1

        if added:
            self._sync_folder_state(open_color_if_first=was_empty)
            self.folders_changed.emit(self.selected_folders())
            self.status_message.emit(
                f"Loaded {added} folder{'s' if added != 1 else ''}.",
                False,
            )
        elif rejected:
            self.status_message.emit(rejected[0], True)

        return added

    def clear_folders(self) -> None:
        if not self._selected_paths:
            return
        self._selected_paths.clear()
        self._sync_folder_state(open_color_if_first=False)
        self.folders_changed.emit([])

    def _sync_folder_state(self, open_color_if_first: bool) -> None:
        count = len(self._selected_paths)
        has_any = count > 0
        self._stage_stack.setCurrentIndex(1 if has_any else 0)
        self._undo_btn.setVisible(has_any)
        self._redo_btn.setVisible(has_any)

        if has_any:
            if open_color_if_first:
                self._active_tool = "color"
                self._inspector_stack.setCurrentIndex(0)
            self._inspector_wrap.setVisible(True)
            if count == 1:
                f = self._selected_paths[0]
                self._target_lbl.setText(f.name)
                self._target_lbl.setToolTip(str(f))
                self._apply_btn.setText("[ apply to folder ]")
            else:
                self._target_lbl.setText(f"{count} folders selected")
                self._target_lbl.setToolTip("\n".join(str(p) for p in self._selected_paths))
                self._apply_btn.setText(f"[ apply to {count} folders ]")
            self._update_inline_text_visibility()
            self._render_preview_now()
        else:
            self._inspector_wrap.setVisible(False)
            self._inline_text_edit.setVisible(False)

        self._sync_dock_selection()

    def set_undo_redo_state(
        self,
        can_undo: bool,
        can_redo: bool,
        undo_desc: str = "",
        redo_desc: str = "",
    ) -> None:
        self._undo_btn.setEnabled(can_undo)
        self._redo_btn.setEnabled(can_redo)
        self._undo_btn.setToolTip(f"Undo: {undo_desc}" if can_undo and undo_desc else "Nothing to undo")
        self._redo_btn.setToolTip(f"Redo: {redo_desc}" if can_redo and redo_desc else "Nothing to redo")
