"""Built-in vector SVG icon library catalog."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pale.config.paths import resource_path


@dataclass(frozen=True)
class IconLibraryEntry:
    """Metadata describing a built-in SVG icon."""

    id: str
    name: str
    category: str
    svg_path: Path
    tags: tuple[str, ...]


_ICON_DEFINITIONS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("star", "Star", "General", ("favorite", "highlight", "important")),
    ("heart", "Heart", "General", ("love", "personal", "liked")),
    ("bookmark", "Bookmark", "General", ("save", "reading", "pin")),
    ("home", "Home", "General", ("user", "main", "house")),
    ("archive", "Archive", "General", ("box", "storage", "backup")),
    ("download", "Download", "General", ("save", "inbox", "files")),
    ("code", "Code", "Development", ("dev", "programming", "source")),
    ("terminal", "Terminal", "Development", ("cli", "shell", "console")),
    ("database", "Database", "Development", ("data", "sql", "storage")),
    ("rocket", "Rocket", "Development", ("launch", "project", "startup")),
    ("bolt", "Bolt", "Development", ("fast", "power", "scripts")),
    ("music", "Music", "Media", ("audio", "songs", "sound")),
    ("video", "Video", "Media", ("movies", "clips", "film")),
    ("camera", "Camera", "Media", ("photos", "pictures", "images")),
    ("palette", "Palette", "Media", ("art", "design", "colors")),
    ("gamepad", "Games", "Media", ("gaming", "play", "controller")),
    ("document", "Documents", "Work", ("files", "notes", "text")),
    ("book", "Books", "Work", ("library", "study", "docs")),
    ("briefcase", "Work", "Work", ("business", "office", "job")),
    ("globe", "Web", "Work", ("internet", "network", "browser")),
    ("cloud", "Cloud", "System", ("sync", "drive", "remote")),
    ("lock", "Private", "System", ("secure", "vault", "password")),
    ("shield", "Security", "System", ("protect", "safe", "guard")),
    ("settings", "Settings", "System", ("config", "tools", "gear")),
]


class IconLibrary:
    """Provides access to Pale's bundled SVG icon catalog."""

    def __init__(self, icons_root: Path | None = None) -> None:
        self._root = icons_root or resource_path("assets/icons")
        self._entries: list[IconLibraryEntry] = []
        self._by_id: dict[str, IconLibraryEntry] = {}

        for icon_id, name, category, tags in _ICON_DEFINITIONS:
            svg_path = self._root / f"{icon_id}.svg"
            if svg_path.exists():
                entry = IconLibraryEntry(
                    id=icon_id,
                    name=name,
                    category=category,
                    svg_path=svg_path,
                    tags=tags,
                )
                self._entries.append(entry)
                self._by_id[icon_id] = entry

    def all(self) -> list[IconLibraryEntry]:
        """Return all built-in icon entries."""
        return list(self._entries)

    def categories(self) -> list[str]:
        """Return ordered category names including ``All``."""
        seen: list[str] = ["All"]
        for entry in self._entries:
            if entry.category not in seen:
                seen.append(entry.category)
        return seen

    def get(self, icon_id: str | None) -> IconLibraryEntry | None:
        """Look up a built-in icon by ID."""
        if not icon_id:
            return None
        return self._by_id.get(icon_id)

    def search(self, query: str = "", category: str = "All") -> list[IconLibraryEntry]:
        """Filter icons by search text and category."""
        q = query.strip().lower()
        results: list[IconLibraryEntry] = []
        for entry in self._entries:
            if category != "All" and entry.category != category:
                continue
            if not q:
                results.append(entry)
                continue
            haystack = " ".join((entry.id, entry.name, entry.category, *entry.tags)).lower()
            if q in haystack:
                results.append(entry)
        return results
