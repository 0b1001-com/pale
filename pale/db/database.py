"""SQLite database connection and schema initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class Database:
    """Thin SQLite wrapper managing schema creation and connections."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection with row dictionary access."""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS customized_folders (
                    folder_path TEXT PRIMARY KEY,
                    folder_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    spec_json TEXT NOT NULL,
                    ico_path TEXT,
                    backup_id TEXT,
                    applied_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS customization_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    folder_path TEXT NOT NULL,
                    action TEXT NOT NULL,
                    spec_json TEXT,
                    ico_path TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS presets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    spec_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_folders_updated
                    ON customized_folders(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_history_created
                    ON customization_history(created_at DESC);
                """
            )
            conn.commit()

    def optimize(self) -> None:
        """Checkpoint WAL and compact SQLite database storage."""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            conn.execute("VACUUM;")
        finally:
            conn.close()
