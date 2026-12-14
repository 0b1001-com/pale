"""Repository for user-saved customization presets."""

from __future__ import annotations

from datetime import datetime, timezone

from pale.core.models import CustomizationSpec, PresetRecord
from pale.db.database import Database


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row_to_preset(row) -> PresetRecord:
    return PresetRecord(
        id=int(row["id"]),
        name=row["name"],
        spec=CustomizationSpec.from_json(row["spec_json"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class PresetRepository:
    """CRUD operations for saved folder customization presets."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def save_preset(self, name: str, spec: CustomizationSpec) -> PresetRecord:
        """Create or update a named preset."""
        cleaned = name.strip()
        if not cleaned:
            raise ValueError("Preset name cannot be empty.")
        now = _utc_now_iso()
        spec_json = spec.to_json()
        with self._db.connect() as conn:
            conn.execute(
                """
                INSERT INTO presets (name, spec_json, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    spec_json = excluded.spec_json,
                    updated_at = excluded.updated_at
                """,
                (cleaned, spec_json, now, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM presets WHERE name = ?", (cleaned,)).fetchone()
        return _row_to_preset(row)

    def list_presets(self) -> list[PresetRecord]:
        """Return all presets sorted alphabetically by name."""
        with self._db.connect() as conn:
            rows = conn.execute("SELECT * FROM presets ORDER BY LOWER(name) ASC").fetchall()
        return [_row_to_preset(r) for r in rows]

    def get_preset(self, preset_id: int) -> PresetRecord | None:
        """Fetch a preset by numeric ID."""
        with self._db.connect() as conn:
            row = conn.execute("SELECT * FROM presets WHERE id = ?", (preset_id,)).fetchone()
        return _row_to_preset(row) if row else None

    def rename_preset(self, preset_id: int, new_name: str) -> PresetRecord | None:
        """Rename an existing preset."""
        cleaned = new_name.strip()
        if not cleaned:
            raise ValueError("Preset name cannot be empty.")
        now = _utc_now_iso()
        with self._db.connect() as conn:
            cur = conn.execute(
                "UPDATE presets SET name = ?, updated_at = ? WHERE id = ?",
                (cleaned, now, preset_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM presets WHERE id = ?", (preset_id,)).fetchone()
        return _row_to_preset(row) if row else None

    def delete_preset(self, preset_id: int) -> bool:
        """Delete a preset by ID."""
        with self._db.connect() as conn:
            cur = conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
            conn.commit()
            return cur.rowcount > 0
