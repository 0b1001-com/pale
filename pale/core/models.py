"""Domain models and enums for Pale folder customization."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from pale.config.palettes import DEFAULT_FOLDER_COLOR, normalize_hex


class IconMode(str, Enum):
    """How an icon/symbol is applied to the customized folder."""

    COLOR_ONLY = "color_only"
    BADGE = "badge"
    REPLACE = "replace"


class TintMode(str, Enum):
    """How built-in or monochrome icons are tinted."""

    AUTO = "auto"
    ORIGINAL = "original"
    CUSTOM = "custom"


class FolderStatus(str, Enum):
    """Lifecycle state of a managed folder record."""

    ACTIVE = "active"
    RESTORED = "restored"
    MISSING = "missing"


FOLDER_STYLES: tuple[str, ...] = ("tilted", "classic", "soft", "solid")


@dataclass
class CustomizationSpec:
    """Complete visual specification for generating and applying a folder icon."""

    color_hex: str = DEFAULT_FOLDER_COLOR
    mode: IconMode = IconMode.COLOR_ONLY
    folder_style: str = "tilted"
    icon_source: str | None = None
    builtin_icon_id: str | None = None
    scale: float = 0.52
    offset_x: int = 0
    offset_y: int = 4
    padding: int = 6
    tint_mode: TintMode = TintMode.AUTO
    tint_color_hex: str = "#FFFFFF"
    text_content: str = ""
    text_font: str = "Archivo"
    text_size: int = 16
    text_color_hex: str | None = None
    text_bold: bool = False
    text_offset_x: int = 0
    text_offset_y: int = 0

    def __post_init__(self) -> None:
        self.color_hex = normalize_hex(self.color_hex)
        self.tint_color_hex = normalize_hex(self.tint_color_hex)
        if not isinstance(self.mode, IconMode):
            self.mode = IconMode(str(self.mode))
        if not isinstance(self.tint_mode, TintMode):
            self.tint_mode = TintMode(str(self.tint_mode))
        if self.folder_style not in FOLDER_STYLES:
            self.folder_style = "tilted"
        self.scale = max(0.15, min(1.0, float(self.scale)))
        self.offset_x = max(-50, min(50, int(self.offset_x)))
        self.offset_y = max(-50, min(50, int(self.offset_y)))
        self.padding = max(0, min(35, int(self.padding)))
        self.text_content = str(self.text_content or "")
        self.text_font = str(self.text_font or "Archivo").strip() or "Archivo"
        self.text_size = max(8, min(72, int(self.text_size)))
        if self.text_color_hex:
            self.text_color_hex = normalize_hex(self.text_color_hex)
        else:
            self.text_color_hex = None
        self.text_bold = bool(self.text_bold)
        self.text_offset_x = max(-50, min(50, int(self.text_offset_x)))
        self.text_offset_y = max(-50, min(50, int(self.text_offset_y)))

    def to_dict(self) -> dict[str, Any]:
        """Serialize specification to a JSON-compatible dictionary."""
        return {
            "color_hex": self.color_hex,
            "mode": self.mode.value,
            "folder_style": self.folder_style,
            "icon_source": self.icon_source,
            "builtin_icon_id": self.builtin_icon_id,
            "scale": round(self.scale, 4),
            "offset_x": self.offset_x,
            "offset_y": self.offset_y,
            "padding": self.padding,
            "tint_mode": self.tint_mode.value,
            "tint_color_hex": self.tint_color_hex,
            "text_content": self.text_content,
            "text_font": self.text_font,
            "text_size": self.text_size,
            "text_color_hex": self.text_color_hex,
            "text_bold": self.text_bold,
            "text_offset_x": self.text_offset_x,
            "text_offset_y": self.text_offset_y,
        }

    def to_json(self) -> str:
        """Serialize specification to compact deterministic JSON."""
        return json.dumps(self.to_dict(), sort_keys=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CustomizationSpec":
        """Deserialize specification from a dictionary."""
        return cls(
            color_hex=data.get("color_hex", DEFAULT_FOLDER_COLOR),
            mode=IconMode(data.get("mode", IconMode.COLOR_ONLY.value)),
            folder_style=str(data.get("folder_style", "tilted")),
            icon_source=data.get("icon_source"),
            builtin_icon_id=data.get("builtin_icon_id"),
            scale=float(data.get("scale", 0.52)),
            offset_x=int(data.get("offset_x", 0)),
            offset_y=int(data.get("offset_y", 4)),
            padding=int(data.get("padding", 6)),
            tint_mode=TintMode(data.get("tint_mode", TintMode.AUTO.value)),
            tint_color_hex=data.get("tint_color_hex", "#FFFFFF"),
            text_content=str(data.get("text_content", "")),
            text_font=str(data.get("text_font", "Archivo")),
            text_size=int(data.get("text_size", 16)),
            text_color_hex=data.get("text_color_hex"),
            text_bold=bool(data.get("text_bold", False)),
            text_offset_x=int(data.get("text_offset_x", 0)),
            text_offset_y=int(data.get("text_offset_y", 0)),
        )

    @classmethod
    def from_json(cls, raw: str) -> "CustomizationSpec":
        """Deserialize specification from JSON text."""
        return cls.from_dict(json.loads(raw))

    def content_key(self, extra_salt: str | None = None) -> str:
        """Compute a deterministic hash key reflecting visual output and external file state."""
        payload = self.to_dict()
        if self.icon_source:
            src_path = Path(self.icon_source)
            if src_path.exists():
                try:
                    stat = src_path.stat()
                    payload["_src_mtime_ns"] = stat.st_mtime_ns
                    payload["_src_size"] = stat.st_size
                except OSError:
                    pass
        if extra_salt:
            payload["_salt"] = extra_salt
        encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()[:16]


@dataclass
class FolderBackup:
    """Snapshot of a folder's original ``desktop.ini`` and attributes prior to customization."""

    backup_id: str
    folder_path: str
    had_desktop_ini: bool
    desktop_ini_attrs: int
    folder_attrs: int
    created_at: str
    ini_backup_file: str | None = None


@dataclass
class HistoryRecord:
    """Stored state of a customized or previously customized folder."""

    folder_path: str
    folder_name: str
    status: FolderStatus
    spec: CustomizationSpec
    ico_path: str | None
    backup_id: str | None
    applied_at: str
    updated_at: str


@dataclass
class HistoryEvent:
    """Audit event in the customization history log."""

    id: int
    folder_path: str
    action: str
    spec: CustomizationSpec | None
    ico_path: str | None
    created_at: str


@dataclass
class PresetRecord:
    """User-saved reusable customization preset."""

    id: int
    name: str
    spec: CustomizationSpec
    created_at: str
    updated_at: str


@dataclass
class OperationResult:
    """Outcome of a single-folder apply, restore, or relocate operation."""

    folder_path: Path
    success: bool
    message: str
    ico_path: Path | None = None


@dataclass
class BatchOperationResult:
    """Aggregated outcome for a single or multi-folder operation."""

    results: list[OperationResult] = field(default_factory=list)
    summary: str = ""

    @property
    def succeeded(self) -> list[OperationResult]:
        return [r for r in self.results if r.success]

    @property
    def failed(self) -> list[OperationResult]:
        return [r for r in self.results if not r.success]

    @property
    def all_succeeded(self) -> bool:
        return bool(self.results) and all(r.success for r in self.results)


@dataclass
class FolderTransition:
    """State transition for one folder used by undo and redo."""

    folder_path: str
    before_spec: CustomizationSpec | None
    before_ico_path: str | None
    before_status: FolderStatus | None
    after_spec: CustomizationSpec | None
    after_ico_path: str | None
    after_status: FolderStatus
    backup_id: str | None


@dataclass
class UndoAction:
    """Atomic undo/redo entry covering one or more folders."""

    description: str
    transitions: list[FolderTransition]


@dataclass(frozen=True)
class StorageStats:
    """Disk consumption breakdown for Pale's persistent cache and data directories."""

    icons_count: int
    icons_bytes: int
    unused_icons_count: int
    unused_icons_bytes: int
    backups_count: int
    backups_bytes: int
    db_logs_bytes: int
    total_bytes: int


def format_bytes(size_bytes: int) -> str:
    """Format a byte count into a human-readable KB/MB/B string."""
    n = max(0, int(size_bytes))
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024.0:.1f} KB"
    return f"{n / (1024.0 * 1024.0):.2f} MB"
