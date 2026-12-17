"""Main Customize workspace: single-folder drop stage, 4 styles, inline text, bottom dock, inspectors."""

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
from pale.ui.widgets.qt_image import pil_to_qpixmap, scaled_pixmap
from pale.ui.widgets.text_panel import TextPanel

_STYLE_THUMB_DEFAULTS: dict[str, str] = {
    "tilted": "#F7B500",
    "classic": "#F9C73D",
    "soft": "#9BC2E6",
    "solid": "#2672BA",
}


class _DropPreviewStage(QFrame):
    """Drop-enabled preview stage accepting a local folder from File Explorer."""

    folders_dropped = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)

    def _set_hover(self, active: bool) -> None:
        if active:
            self.setStyleSheet(
                "_DropPreviewStage { border: 2px dashed #1A1A1A; border-radius: 10px; background-color: rgba(0, 0, 0, 0.04); }"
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


def _make_text_glyph_icon(size: int = 24, color_hex: str = "#444444") -> QIcon:
    qimg = QImage(size, size, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    font = QFont("Impact", int(round(size * 0.78)))
    p.setFont(font)
    p.setPen(QColor(color_hex))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, "A")
    p.end()
    return QIcon(QPixmap.fromImage(qimg))


def _render_ui_svg_icon(svg_path: Path, size: int = 24) -> QIcon:
    renderer = QSvgRenderer(QByteArray(svg_path.read_bytes()))
    qimg = QImage(size * 2, size * 2, QImage.Format.Format_RGBA8888)
    qimg.fill(Qt.GlobalColor.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    default_sz = renderer.defaultSize()
    if default_sz.width() > 0 and default_sz.height() > 0:
        scale = min((size * 2) / default_sz.width(), (size * 2) / default_sz.height())
        dw = default_sz.width() * scale
        dh = default_sz.height() * scale
        target = QRectF(((size * 2) - dw) / 2.0, ((size * 2) - dh) / 2.0, dw, dh)
    else:
        target = QRectF(0, 0, size * 2, size * 2)
    renderer.render(p, target)
    p.end()
    return QIcon(QPixmap.fromImage(qimg))


class _DockToolButton(QPushButton):
    """Vertical icon-above-label button inside the bottom tool dock (underline-only active state)."""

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

        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        font = self._text_lbl.font()
        font.setUnderline(checked)
        font.setBold(checked)
        self._text_lbl.setFont(font)

    def set_icon_pixmap(self, icon: QIcon) -> None:
        self._icon_lbl.setPixmap(icon.pixmap(24, 24))


class CustomizeWorkspace(QWidget):
    """Single-folder preview drop stage, 4 styles, inline text, bottom dock, and right inspector."""

    folders_changed = Signal(list)
    error_message = Signal(str)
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
        self._is_applied = False

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(12)
        self._debounce.timeout.connect(self._render_preview_now)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 4, 16, 14)
        outer.setSpacing(20)

        # Center Column: Preview Stage + Bottom 4-Tool Dock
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

        self._remove_folder_btn = QPushButton("remove folder")
        self._remove_folder_btn.setObjectName("ActionLink")
        self._remove_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_folder_btn.setToolTip("Remove selected folder and return to drop zone")
        self._remove_folder_btn.setVisible(False)
        self._remove_folder_btn.clicked.connect(self.clear_folders)
        preview_top.addWidget(self._remove_folder_btn)
        center_col.addLayout(preview_top)

        # Main Drop Preview Stage + 4 vertical folder style icons on the right
        self._stage = _DropPreviewStage(self)
        self._stage.folders_dropped.connect(self.add_folders)
        stage_layout = QHBoxLayout(self._stage)
        stage_layout.setContentsMargins(12, 8, 8, 8)
        stage_layout.setSpacing(12)

        self._stage_stack = QStackedWidget()

        # Empty drop prompt page
        empty_page = QWidget()
        empty_l = QVBoxLayout(empty_page)
        empty_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_drop_btn = QPushButton("[ drag folder here from file explorer, or click to browse ]")
        self._empty_drop_btn.setObjectName("ActionLink")
        self._empty_drop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._empty_drop_btn.setToolTip("Drag a folder from File Explorer or click to browse")
        self._empty_drop_btn.clicked.connect(self.open_add_dialog)
        empty_l.addWidget(self._empty_drop_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self._stage_stack.addWidget(empty_page)

        # Active folder preview page (single folder title on top)
        loaded_page = QWidget()
        loaded_l = QVBoxLayout(loaded_page)
        loaded_l.setContentsMargins(0, 4, 0, 4)
        loaded_l.setSpacing(8)
        loaded_l.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._target_lbl = QLabel("")
        self._target_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._target_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        loaded_l.addWidget(self._target_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        # Folder image + inline editable text overlay stacked cleanly in a grid cell
        preview_box = QWidget()
        preview_box.setFixedSize(220, 220)
        self._preview_grid = QGridLayout(preview_box)
        self._preview_grid.setContentsMargins(0, 0, 0, 0)

        self._preview_lbl = QLabel()
        self._preview_lbl.setFixedSize(220, 220)
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_grid.addWidget(self._preview_lbl, 0, 0)

        self._inline_wrap = QWidget()
        self._inline_wrap.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._inline_layout = QVBoxLayout(self._inline_wrap)
        self._inline_layout.setContentsMargins(18, 52, 18, 22)
        self._inline_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._inline_text_edit = QLineEdit()
        self._inline_text_edit.setObjectName("InlineFolderText")
        self._inline_text_edit.setPlaceholderText("edit text")
        self._inline_text_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._inline_text_edit.setFixedWidth(168)
        self._inline_text_edit.setVisible(False)
        self._inline_text_edit.textEdited.connect(self._on_inline_text_edited)
        self._inline_layout.addWidget(self._inline_text_edit, alignment=Qt.AlignmentFlag.AlignCenter)

        self._preview_grid.addWidget(self._inline_wrap, 0, 0)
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

        # Bottom 4-tool dock bar (Color, Text, Badge, Presets)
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
            ("badge", "Badge"),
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

        # Right Contextual Inspector Stack (hidden when no folder is selected)
        self._inspector_wrap = QWidget()
        self._inspector_wrap.setFixedWidth(282)
        insp_layout = QVBoxLayout(self._inspector_wrap)
        insp_layout.setContentsMargins(0, 24, 0, 0)
        insp_layout.setSpacing(0)

        self._inspector_stack = QStackedWidget()

        self.color_panel = ColorPanel(
            initial_color=DEFAULT_FOLDER_COLOR,
            custom_colors=custom_colors,
        )
        self.color_panel.color_changed.connect(self._on_color_changed)
        self.color_panel.custom_colors_changed.connect(self.custom_colors_changed.emit)
        self._inspector_stack.addWidget(self.color_panel)

        self.text_panel = TextPanel(
            custom_colors_provider=self.color_panel.custom_colors,
        )
        self.text_panel.text_changed.connect(self._on_text_panel_changed)
        self.text_panel.remove_text_requested.connect(self._on_remove_text)
        self.text_panel.custom_colors_updated.connect(self._sync_custom_colors_from_dialog)
        self._inspector_stack.addWidget(self.text_panel)

        self.icon_panel = IconPanel(
            self._library,
            custom_colors_provider=self.color_panel.custom_colors,
        )
        self.icon_panel.spec_changed.connect(self._on_badge_changed)
        self.icon_panel.custom_colors_updated.connect(self._sync_custom_colors_from_dialog)
        self._inspector_stack.addWidget(self.icon_panel)

        self.presets_panel = PresetsPanel(self._library)
        self._inspector_stack.addWidget(self.presets_panel)

        insp_layout.addWidget(self._inspector_stack)
        insp_layout.addStretch()
        self._inspector_wrap.setVisible(False)
        outer.addWidget(self._inspector_wrap)

        self._refresh_dock_icons()
        self._refresh_style_thumbnails()
        self.set_folder_style("tilted", emit=False)
        self._sync_dock_selection()

    def _sync_custom_colors_from_dialog(self, colors: list[str]) -> None:
        for i, c in enumerate(colors[: len(self.color_panel._custom_swatches)]):
            self.color_panel._custom_colors[i] = c
            self.color_panel._custom_swatches[i].set_color(c)
        self.custom_colors_changed.emit(list(self.color_panel._custom_colors))

    def _refresh_dock_icons(self, text_icon_hex: str = "#444444") -> None:
        self._dock_buttons["color"].set_icon_pixmap(
            _make_color_swatch_icon(self.color_panel.current_color(), 24)
        )
        self._dock_buttons["text"].set_icon_pixmap(_make_text_glyph_icon(24, text_icon_hex))

        badge_svg = resource_path("assets/ui/icon_icon.svg")
        if badge_svg.exists():
            self._dock_buttons["badge"].set_icon_pixmap(_render_ui_svg_icon(badge_svg, 24))

        presets_svg = resource_path("assets/ui/presets_icon.svg")
        if presets_svg.exists():
            self._dock_buttons["presets"].set_icon_pixmap(_render_ui_svg_icon(presets_svg, 24))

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

    def is_applied(self) -> bool:
        return self._is_applied

    def set_applied_state(self, applied: bool) -> None:
        self._is_applied = bool(applied)
        if self._is_applied:
            self._apply_btn.setText("[ applied \u2713 ]")
            self._apply_btn.setObjectName("ActionLinkApplied")
        else:
            self._apply_btn.setText("[ apply to folder ]")
            self._apply_btn.setObjectName("ActionLinkPrimary")
        self._apply_btn.style().unpolish(self._apply_btn)
        self._apply_btn.style().polish(self._apply_btn)

    def set_folder_style(self, style_key: str, emit: bool = True) -> None:
        if style_key not in FOLDER_STYLES:
            style_key = "tilted"
        self._folder_style = style_key
        for sk, btn in self._style_buttons.items():
            btn.setChecked(sk == style_key)
        if emit:
            self.set_applied_state(False)
            self._render_preview_now()

    def set_active_tool(self, tool_key: str) -> None:
        mapping = {"color": 0, "text": 1, "badge": 2, "presets": 3}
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
        color = tv["text_color_hex"] or "#1E242B"
        ox = int(round(tv["text_offset_x"] * 2.0))
        oy = int(round(tv["text_offset_y"] * 2.0))
        self._inline_layout.setContentsMargins(18 + ox, 52 + oy, 18 - ox, 22 - oy)
        self._inline_text_edit.setStyleSheet(
            f"QLineEdit#InlineFolderText {{"
            f"  background: transparent; border: none;"
            f"  font-family: '{tv['text_font']}'; font-size: {px_size}px; font-weight: {weight};"
            f"  color: {color};"
            f"}}"
        )

    def _on_color_changed(self, hex_code: str) -> None:
        self._dock_buttons["color"].set_icon_pixmap(_make_color_swatch_icon(hex_code, 24))
        self.set_applied_state(False)
        self._schedule_preview()

    def _on_badge_changed(self) -> None:
        self.set_applied_state(False)
        self._render_preview_now()

    def _on_inline_text_edited(self, text: str) -> None:
        if self._syncing_text:
            return
        self._syncing_text = True
        try:
            self.text_panel.set_text_content(text, emit=False)
        finally:
            self._syncing_text = False
        self.set_applied_state(False)
        self._render_preview_now()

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
        self.set_applied_state(False)
        self._render_preview_now()

    def _on_remove_text(self) -> None:
        self._syncing_text = True
        try:
            self._inline_text_edit.setText("")
        finally:
            self._syncing_text = False
        self._sync_inline_font_style()
        self.set_applied_state(False)
        self._render_preview_now()

    def _schedule_preview(self) -> None:
        self._debounce.start()

    def _render_preview_now(self) -> None:
        if not self._selected_paths:
            return
        spec = self.current_spec()
        # Hide baked text only while the Text inline editor is visible so text never doubles
        if self._active_tool == "text":
            preview_spec = CustomizationSpec.from_dict({**spec.to_dict(), "text_content": ""})
        else:
            preview_spec = spec
        img = render_folder_image(preview_spec, size=256, library=self._library, fast_preview=True)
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
            text_offset_x=spec.text_offset_x,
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
        """Select a single folder (replacing any previous selection)."""
        was_empty = len(self._selected_paths) == 0
        first_error = ""

        for raw in paths:
            res = validate_folder_target(raw)
            if not res.valid:
                if not first_error:
                    first_error = f"{raw.name or raw}: {res.reason}"
                continue
            resolved = raw.resolve()
            self._selected_paths = [resolved]
            self.set_applied_state(False)
            self._sync_folder_state(open_color_if_first=was_empty)
            self.folders_changed.emit(self.selected_folders())
            return 1

        if first_error:
            self.error_message.emit(first_error)
        return 0

    def clear_folders(self) -> None:
        if not self._selected_paths:
            return
        self._selected_paths.clear()
        self._sync_folder_state(open_color_if_first=False)
        self.folders_changed.emit([])

    def _sync_folder_state(self, open_color_if_first: bool) -> None:
        has_any = bool(self._selected_paths)
        self._stage_stack.setCurrentIndex(1 if has_any else 0)
        self._undo_btn.setVisible(has_any)
        self._redo_btn.setVisible(has_any)
        self._remove_folder_btn.setVisible(has_any)

        if has_any:
            if open_color_if_first:
                self._active_tool = "color"
                self._inspector_stack.setCurrentIndex(0)
            self._inspector_wrap.setVisible(True)
            f = self._selected_paths[0]
            self._target_lbl.setText(f.name)
            self._target_lbl.setToolTip(str(f))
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
