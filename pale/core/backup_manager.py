"""Backup and restore manager for pre-customization folder states."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pale.core.models import FolderBackup
from pale.windows.attributes import IS_WINDOWS, get_attributes
from pale.windows.desktop_ini import read_desktop_ini, remove_icon_keys, restore_raw_desktop_ini

logger = logging.getLogger(__name__)


class BackupManager:
    """Persists raw ``desktop.ini`` and Win32 attribute snapshots before modifying folders."""

    def __init__(self, backups_dir: Path) -> None:
        self.backups_dir = Path(backups_dir)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def _meta_path(self, backup_id: str) -> Path:
        return self.backups_dir / f"{backup_id}.json"

    def _ini_path(self, backup_id: str) -> Path:
        return self.backups_dir / f"{backup_id}.ini"

    def create_backup(self, folder_path: Path) -> FolderBackup:
        """Capture the current ``desktop.ini`` and attribute state of ``folder_path``."""
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        backup_id = uuid.uuid4().hex[:16]
        ini_state = read_desktop_ini(folder_path)
        ini_file_path = folder_path / "desktop.ini"

        desktop_ini_attrs = 0
        folder_attrs = 0
        if IS_WINDOWS:
            try:
                folder_attrs = get_attributes(folder_path)
            except OSError:
                folder_attrs = 0
            if ini_state.exists and ini_file_path.exists():
                try:
                    desktop_ini_attrs = get_attributes(ini_file_path)
                except OSError:
                    desktop_ini_attrs = 0

        ini_backup_filename: str | None = None
        if ini_state.exists and ini_state.raw_bytes is not None:
            ini_backup_filename = f"{backup_id}.ini"
            self._ini_path(backup_id).write_bytes(ini_state.raw_bytes)

        backup = FolderBackup(
            backup_id=backup_id,
            folder_path=str(folder_path.resolve()),
            had_desktop_ini=ini_state.exists,
            desktop_ini_attrs=desktop_ini_attrs,
            folder_attrs=folder_attrs,
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ini_backup_file=ini_backup_filename,
        )
        self._meta_path(backup_id).write_text(
            json.dumps(asdict(backup), indent=2),
            encoding="utf-8",
        )
        logger.info("Created backup %s for %s", backup_id, folder_path)
        return backup

    def load_backup(self, backup_id: str | None) -> FolderBackup | None:
        """Load a previously saved backup record."""
        if not backup_id:
            return None
        meta_path = self._meta_path(backup_id)
        if not meta_path.exists():
            return None
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            return FolderBackup(**data)
        except (OSError, TypeError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load backup %s: %s", backup_id, exc)
            return None

    def restore_backup(self, folder_path: Path, backup: FolderBackup | None) -> None:
        """Restore ``folder_path`` to its pre-customization state."""
        if backup is None:
            remove_icon_keys(folder_path)
            return

        if backup.had_desktop_ini and backup.ini_backup_file:
            ini_backup_path = self.backups_dir / backup.ini_backup_file
            if ini_backup_path.exists():
                raw_bytes = ini_backup_path.read_bytes()
                restore_raw_desktop_ini(
                    folder_path,
                    raw_bytes=raw_bytes,
                    desktop_ini_attrs=backup.desktop_ini_attrs,
                    folder_attrs=backup.folder_attrs,
                )
                return

        remove_icon_keys(folder_path)
        restore_raw_desktop_ini(
            folder_path,
            raw_bytes=None,
            desktop_ini_attrs=0,
            folder_attrs=backup.folder_attrs,
        )
