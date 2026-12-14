"""Repository for customized folders and audit history records."""

from __future__ import annotations

from datetime import datetime, timezone

from pale.core.models import (
    CustomizationSpec,
    FolderStatus,
    HistoryEvent,
    HistoryRecord,
)
from pale.db.database import Database


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row_to_record(row) -> HistoryRecord:
    return HistoryRecord(
        folder_path=row["folder_path"],
        folder_name=row["folder_name"],
        status=FolderStatus(row["status"]),
        spec=CustomizationSpec.from_json(row["spec_json"]),
        ico_path=row["ico_path"],
        backup_id=row["backup_id"],
        applied_at=row["applied_at"],
        updated_at=row["updated_at"],
    )


class HistoryRepository:
    """CRUD operations for ``customized_folders`` and ``customization_history``."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def upsert_folder(
        self,
        folder_path: str,
        folder_name: str,
        status: FolderStatus,
        spec: CustomizationSpec,
        ico_path: str | None,
        backup_id: str | None,
    ) -> HistoryRecord:
        """Insert or update a managed folder's latest state."""
        now = _utc_now_iso()
        spec_json = spec.to_json()
        with self._db.connect() as conn:
            existing = conn.execute(
                "SELECT applied_at, backup_id FROM customized_folders WHERE folder_path = ?",
                (folder_path,),
            ).fetchone()
            applied_at = existing["applied_at"] if existing else now
            effective_backup = backup_id if backup_id is not None else (
                existing["backup_id"] if existing else None
            )
            conn.execute(
                """
                INSERT INTO customized_folders (
                    folder_path, folder_name, status, spec_json, ico_path, backup_id, applied_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(folder_path) DO UPDATE SET
                    folder_name = excluded.folder_name,
                    status = excluded.status,
                    spec_json = excluded.spec_json,
                    ico_path = excluded.ico_path,
                    backup_id = COALESCE(excluded.backup_id, customized_folders.backup_id),
                    updated_at = excluded.updated_at
                """,
                (
                    folder_path,
                    folder_name,
                    status.value,
                    spec_json,
                    ico_path,
                    effective_backup,
                    applied_at,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM customized_folders WHERE folder_path = ?",
                (folder_path,),
            ).fetchone()
        return _row_to_record(row)

    def get_folder(self, folder_path: str) -> HistoryRecord | None:
        """Fetch a single managed folder record by path."""
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM customized_folders WHERE folder_path = ?",
                (folder_path,),
            ).fetchone()
        return _row_to_record(row) if row else None

    def list_folders(self, limit: int | None = None) -> list[HistoryRecord]:
        """Return managed folders ordered from most recently updated to oldest."""
        query = "SELECT * FROM customized_folders ORDER BY updated_at DESC"
        params: tuple = ()
        if limit is not None:
            query += " LIMIT ?"
            params = (limit,)
        with self._db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_row_to_record(r) for r in rows]

    def update_status(self, folder_path: str, status: FolderStatus) -> None:
        """Update only the status and timestamp of a managed folder."""
        now = _utc_now_iso()
        with self._db.connect() as conn:
            conn.execute(
                "UPDATE customized_folders SET status = ?, updated_at = ? WHERE folder_path = ?",
                (status.value, now, folder_path),
            )
            conn.commit()

    def relocate_folder(self, old_path: str, new_path: str, new_name: str, new_status: FolderStatus) -> bool:
        """Move a folder record from ``old_path`` to ``new_path`` after user rename/move."""
        now = _utc_now_iso()
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM customized_folders WHERE folder_path = ?",
                (old_path,),
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM customized_folders WHERE folder_path = ?", (new_path,))
            conn.execute(
                """
                UPDATE customized_folders
                SET folder_path = ?, folder_name = ?, status = ?, updated_at = ?
                WHERE folder_path = ?
                """,
                (new_path, new_name, new_status.value, now, old_path),
            )
            conn.commit()
        return True

    def delete_folder(self, folder_path: str) -> bool:
        """Remove a managed folder record from the table."""
        with self._db.connect() as conn:
            cur = conn.execute(
                "DELETE FROM customized_folders WHERE folder_path = ?",
                (folder_path,),
            )
            conn.commit()
            return cur.rowcount > 0

    def record_event(
        self,
        folder_path: str,
        action: str,
        spec: CustomizationSpec | None = None,
        ico_path: str | None = None,
    ) -> int:
        """Append an event entry to ``customization_history``."""
        now = _utc_now_iso()
        spec_json = spec.to_json() if spec is not None else None
        with self._db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO customization_history (folder_path, action, spec_json, ico_path, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (folder_path, action, spec_json, ico_path, now),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_events(self, limit: int = 100) -> list[HistoryEvent]:
        """List recent audit events."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM customization_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        events: list[HistoryEvent] = []
        for r in rows:
            spec = CustomizationSpec.from_json(r["spec_json"]) if r["spec_json"] else None
            events.append(
                HistoryEvent(
                    id=int(r["id"]),
                    folder_path=r["folder_path"],
                    action=r["action"],
                    spec=spec,
                    ico_path=r["ico_path"],
                    created_at=r["created_at"],
                )
            )
        return events

    def referenced_ico_paths(self) -> set[str]:
        """Return all ``ico_path`` values currently referenced by active folders."""
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT ico_path FROM customized_folders WHERE status = ? AND ico_path IS NOT NULL",
                (FolderStatus.ACTIVE.value,),
            ).fetchall()
        return {str(r["ico_path"]) for r in rows if r["ico_path"]}
