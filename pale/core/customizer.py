"""High-level orchestrator for customizing, restoring, tracking, and undoing folders."""

from __future__ import annotations

import logging
from pathlib import Path

from pale.config.paths import AppPaths
from pale.core.backup_manager import BackupManager
from pale.core.models import (
    BatchOperationResult,
    CustomizationSpec,
    FolderStatus,
    FolderTransition,
    HistoryRecord,
    OperationResult,
    StorageStats,
    UndoAction,
)
from pale.core.undo_manager import UndoManager
from pale.core.validators import validate_folder_target
from pale.db.database import Database
from pale.db.history_repo import HistoryRepository
from pale.db.preset_repo import PresetRepository
from pale.icons.ico_writer import expected_ico_path, generate_cached_ico
from pale.icons.library import IconLibrary
from pale.windows.desktop_ini import set_folder_icon
from pale.windows.shell_notify import (
    apply_shell_folder_icon,
    clear_shell_folder_icon,
    notify_folder_updated,
)

logger = logging.getLogger(__name__)


class FolderCustomizer:
    """Coordinates icon generation, Windows Shell updates, backups, SQLite history, and undo/redo."""

    def __init__(
        self,
        paths: AppPaths,
        library: IconLibrary | None = None,
    ) -> None:
        self.paths = paths
        self.paths.ensure_dirs()
        self.db = Database(self.paths.db_path)
        self.history = HistoryRepository(self.db)
        self.presets = PresetRepository(self.db)
        self.backups = BackupManager(self.paths.backups_dir)
        self.undo_manager = UndoManager()
        self.library = library or IconLibrary()

    def apply_to_folders(
        self,
        folders: list[Path],
        spec: CustomizationSpec,
    ) -> BatchOperationResult:
        """Apply ``spec`` to one or more folders safely."""
        unique_folders = self._deduplicate_folders(folders)
        if not unique_folders:
            return BatchOperationResult(results=[], summary="No folders selected.")

        try:
            ico_path = generate_cached_ico(
                spec=spec,
                icons_dir=self.paths.icons_dir,
                library=self.library,
            )
        except Exception as exc:
            logger.exception("Failed to generate folder icon")
            results = [
                OperationResult(folder, False, f"Icon generation failed: {exc}")
                for folder in unique_folders
            ]
            return BatchOperationResult(results=results, summary=f"Icon generation failed: {exc}")

        results: list[OperationResult] = []
        transitions: list[FolderTransition] = []

        for folder in unique_folders:
            res, transition = self._apply_single(folder, spec, ico_path)
            results.append(res)
            if transition is not None:
                transitions.append(transition)

        if transitions:
            count = len(transitions)
            label = (
                f"Customize '{Path(transitions[0].folder_path).name}'"
                if count == 1
                else f"Customize {count} folders"
            )
            self.undo_manager.push(UndoAction(description=label, transitions=transitions))

        ok_count = sum(1 for r in results if r.success)
        fail_count = len(results) - ok_count
        summary = self._format_summary("Applied icon to", ok_count, fail_count)
        return BatchOperationResult(results=results, summary=summary)

    def _apply_single(
        self,
        folder: Path,
        spec: CustomizationSpec,
        ico_path: Path,
    ) -> tuple[OperationResult, FolderTransition | None]:
        validation = validate_folder_target(folder)
        if not validation.valid:
            return OperationResult(folder, False, validation.reason), None

        resolved = folder.resolve()
        resolved_str = str(resolved)
        existing = self.history.get_folder(resolved_str)

        before_spec = existing.spec if (existing and existing.status == FolderStatus.ACTIVE) else None
        before_ico = existing.ico_path if (existing and existing.status == FolderStatus.ACTIVE) else None
        before_status = existing.status if existing else None

        # Only snapshot the pre-Pale state if there is no active backup yet.
        backup_id: str | None = existing.backup_id if existing else None
        if existing is None or existing.status != FolderStatus.ACTIVE or not self.backups.load_backup(backup_id):
            try:
                backup = self.backups.create_backup(resolved)
                backup_id = backup.backup_id
            except OSError as exc:
                logger.warning("Backup failed for %s: %s", resolved, exc)
                return OperationResult(resolved, False, f"Backup failed: {exc}"), None

        try:
            apply_shell_folder_icon(resolved, ico_path, icon_index=0)
            set_folder_icon(resolved, ico_path, icon_index=0)
            notify_folder_updated(resolved)
        except OSError as exc:
            logger.warning("Failed to apply icon to %s: %s", resolved, exc)
            return OperationResult(resolved, False, f"Could not write desktop.ini: {exc}"), None

        self.history.upsert_folder(
            folder_path=resolved_str,
            folder_name=resolved.name,
            status=FolderStatus.ACTIVE,
            spec=spec,
            ico_path=str(ico_path),
            backup_id=backup_id,
        )
        self.history.record_event(
            folder_path=resolved_str,
            action="apply",
            spec=spec,
            ico_path=str(ico_path),
        )

        transition = FolderTransition(
            folder_path=resolved_str,
            before_spec=before_spec,
            before_ico_path=before_ico,
            before_status=before_status,
            after_spec=spec,
            after_ico_path=str(ico_path),
            after_status=FolderStatus.ACTIVE,
            backup_id=backup_id,
        )
        return OperationResult(resolved, True, "Applied", ico_path=ico_path), transition

    def restore_folders(self, folders: list[Path]) -> BatchOperationResult:
        """Restore one or more folders to their pre-customization appearance."""
        unique_folders = self._deduplicate_folders(folders)
        if not unique_folders:
            return BatchOperationResult(results=[], summary="No folders selected.")

        results: list[OperationResult] = []
        transitions: list[FolderTransition] = []

        for folder in unique_folders:
            res, transition = self._restore_single(folder)
            results.append(res)
            if transition is not None:
                transitions.append(transition)

        if transitions:
            count = len(transitions)
            label = (
                f"Restore '{Path(transitions[0].folder_path).name}'"
                if count == 1
                else f"Restore {count} folders"
            )
            self.undo_manager.push(UndoAction(description=label, transitions=transitions))

        ok_count = sum(1 for r in results if r.success)
        fail_count = len(results) - ok_count
        summary = self._format_summary("Restored", ok_count, fail_count)
        return BatchOperationResult(results=results, summary=summary)

    def _restore_single(self, folder: Path) -> tuple[OperationResult, FolderTransition | None]:
        validation = validate_folder_target(folder)
        if not validation.valid:
            return OperationResult(folder, False, validation.reason), None

        resolved = folder.resolve()
        resolved_str = str(resolved)
        existing = self.history.get_folder(resolved_str)
        backup = self.backups.load_backup(existing.backup_id) if existing else None

        try:
            clear_shell_folder_icon(resolved)
            self.backups.restore_backup(resolved, backup)
            notify_folder_updated(resolved)
        except OSError as exc:
            logger.warning("Restore failed for %s: %s", resolved, exc)
            return OperationResult(resolved, False, f"Restore failed: {exc}"), None

        prev_spec = existing.spec if existing else CustomizationSpec()
        prev_ico = existing.ico_path if existing else None
        prev_status = existing.status if existing else FolderStatus.ACTIVE
        backup_id = existing.backup_id if existing else None

        if existing is not None:
            self.history.update_status(resolved_str, FolderStatus.RESTORED)
        self.history.record_event(
            folder_path=resolved_str,
            action="restore",
            spec=prev_spec if existing else None,
            ico_path=None,
        )

        transition = FolderTransition(
            folder_path=resolved_str,
            before_spec=prev_spec if prev_status == FolderStatus.ACTIVE else None,
            before_ico_path=prev_ico if prev_status == FolderStatus.ACTIVE else None,
            before_status=prev_status,
            after_spec=None,
            after_ico_path=None,
            after_status=FolderStatus.RESTORED,
            backup_id=backup_id,
        )
        return OperationResult(resolved, True, "Restored"), transition

    def undo(self) -> BatchOperationResult:
        """Undo the most recent customization or restore operation."""
        action = self.undo_manager.pop_undo()
        if action is None:
            return BatchOperationResult(results=[], summary="Nothing to undo.")

        results: list[OperationResult] = []
        for tr in action.transitions:
            folder = Path(tr.folder_path)
            if not folder.exists() or not folder.is_dir():
                results.append(OperationResult(folder, False, "Folder no longer exists."))
                continue
            try:
                if tr.before_spec is not None:
                    ico_path = (
                        Path(tr.before_ico_path)
                        if tr.before_ico_path and Path(tr.before_ico_path).exists()
                        else generate_cached_ico(tr.before_spec, self.paths.icons_dir, self.library)
                    )
                    apply_shell_folder_icon(folder, ico_path, icon_index=0)
                    set_folder_icon(folder, ico_path, icon_index=0)
                    notify_folder_updated(folder)
                    self.history.upsert_folder(
                        folder_path=tr.folder_path,
                        folder_name=folder.name,
                        status=FolderStatus.ACTIVE,
                        spec=tr.before_spec,
                        ico_path=str(ico_path),
                        backup_id=tr.backup_id,
                    )
                    self.history.record_event(tr.folder_path, "undo", tr.before_spec, str(ico_path))
                    results.append(OperationResult(folder, True, "Undone", ico_path=ico_path))
                else:
                    backup = self.backups.load_backup(tr.backup_id)
                    clear_shell_folder_icon(folder)
                    self.backups.restore_backup(folder, backup)
                    notify_folder_updated(folder)
                    if self.history.get_folder(tr.folder_path):
                        self.history.update_status(tr.folder_path, FolderStatus.RESTORED)
                    self.history.record_event(tr.folder_path, "undo", None, None)
                    results.append(OperationResult(folder, True, "Undone"))
            except OSError as exc:
                results.append(OperationResult(folder, False, f"Undo failed: {exc}"))

        ok = sum(1 for r in results if r.success)
        fail = len(results) - ok
        return BatchOperationResult(
            results=results,
            summary=f"Undid '{action.description}' ({ok} succeeded, {fail} failed)" if fail else f"Undid: {action.description}",
        )

    def redo(self) -> BatchOperationResult:
        """Redo the most recently undone customization or restore operation."""
        action = self.undo_manager.pop_redo()
        if action is None:
            return BatchOperationResult(results=[], summary="Nothing to redo.")

        results: list[OperationResult] = []
        for tr in action.transitions:
            folder = Path(tr.folder_path)
            if not folder.exists() or not folder.is_dir():
                results.append(OperationResult(folder, False, "Folder no longer exists."))
                continue
            try:
                if tr.after_spec is not None and tr.after_status == FolderStatus.ACTIVE:
                    ico_path = (
                        Path(tr.after_ico_path)
                        if tr.after_ico_path and Path(tr.after_ico_path).exists()
                        else generate_cached_ico(tr.after_spec, self.paths.icons_dir, self.library)
                    )
                    apply_shell_folder_icon(folder, ico_path, icon_index=0)
                    set_folder_icon(folder, ico_path, icon_index=0)
                    notify_folder_updated(folder)
                    self.history.upsert_folder(
                        folder_path=tr.folder_path,
                        folder_name=folder.name,
                        status=FolderStatus.ACTIVE,
                        spec=tr.after_spec,
                        ico_path=str(ico_path),
                        backup_id=tr.backup_id,
                    )
                    self.history.record_event(tr.folder_path, "redo", tr.after_spec, str(ico_path))
                    results.append(OperationResult(folder, True, "Redone", ico_path=ico_path))
                else:
                    backup = self.backups.load_backup(tr.backup_id)
                    clear_shell_folder_icon(folder)
                    self.backups.restore_backup(folder, backup)
                    notify_folder_updated(folder)
                    if self.history.get_folder(tr.folder_path):
                        self.history.update_status(tr.folder_path, FolderStatus.RESTORED)
                    self.history.record_event(tr.folder_path, "redo", None, None)
                    results.append(OperationResult(folder, True, "Redone"))
            except OSError as exc:
                results.append(OperationResult(folder, False, f"Redo failed: {exc}"))

        ok = sum(1 for r in results if r.success)
        fail = len(results) - ok
        return BatchOperationResult(
            results=results,
            summary=f"Redid '{action.description}' ({ok} succeeded, {fail} failed)" if fail else f"Redid: {action.description}",
        )

    def upgrade_active_icons(self) -> int:
        """Re-generate and re-apply outdated cached icons for active customized folders."""
        upgraded = 0
        for rec in self.history.list_folders():
            if rec.status != FolderStatus.ACTIVE:
                continue
            folder = Path(rec.folder_path)
            if not folder.exists() or not folder.is_dir():
                continue
            target_ico = str(expected_ico_path(rec.spec, self.paths.icons_dir))
            if rec.ico_path == target_ico and Path(target_ico).exists():
                continue
            try:
                ico_path = generate_cached_ico(rec.spec, self.paths.icons_dir, self.library)
                apply_shell_folder_icon(folder, ico_path, icon_index=0)
                set_folder_icon(folder, ico_path, icon_index=0)
                notify_folder_updated(folder)
                self.history.upsert_folder(
                    folder_path=rec.folder_path,
                    folder_name=folder.name,
                    status=FolderStatus.ACTIVE,
                    spec=rec.spec,
                    ico_path=str(ico_path),
                    backup_id=rec.backup_id,
                )
                upgraded += 1
            except OSError as exc:
                logger.debug("Could not upgrade icon for %s: %s", folder, exc)
        return upgraded

    def refresh_statuses(self) -> list[HistoryRecord]:
        """Reconcile tracked folders against the filesystem (detecting moved/deleted ones)."""
        records = self.history.list_folders()
        for rec in records:
            p = Path(rec.folder_path)
            exists = p.exists() and p.is_dir()
            if not exists and rec.status != FolderStatus.MISSING:
                self.history.update_status(rec.folder_path, FolderStatus.MISSING)
            elif exists and rec.status == FolderStatus.MISSING:
                # Reappeared at original path: mark active if desktop.ini still points to Pale icon, else restored
                ini = p / "desktop.ini"
                new_status = FolderStatus.ACTIVE if ini.exists() else FolderStatus.RESTORED
                self.history.update_status(rec.folder_path, new_status)
        return self.history.list_folders()

    def relocate_folder(self, old_path: Path, new_path: Path) -> OperationResult:
        """Update database tracking after a customized folder was moved or renamed."""
        validation = validate_folder_target(new_path)
        if not validation.valid:
            return OperationResult(new_path, False, validation.reason)

        resolved_new = new_path.resolve()
        old_str = str(old_path)
        rec = self.history.get_folder(old_str)
        if rec is None:
            return OperationResult(resolved_new, False, "Original folder record was not found.")

        ok = self.history.relocate_folder(
            old_path=old_str,
            new_path=str(resolved_new),
            new_name=resolved_new.name,
            new_status=FolderStatus.ACTIVE if (resolved_new / "desktop.ini").exists() else FolderStatus.RESTORED,
        )
        if not ok:
            return OperationResult(resolved_new, False, "Could not update folder record.")

        self.history.record_event(
            folder_path=str(resolved_new),
            action="relocate",
            spec=rec.spec,
            ico_path=rec.ico_path,
        )
        return OperationResult(resolved_new, True, f"Relocated record to {resolved_new}")

    def _referenced_ico_set(self) -> set[str]:
        return {
            str(Path(p).resolve())
            for p in (self.history.referenced_ico_paths() | self.undo_manager.referenced_ico_paths())
            if p
        }

    def get_storage_stats(self) -> StorageStats:
        """Measure disk usage across generated icons, backups, database, and logs."""
        referenced = self._referenced_ico_set()

        icons_count = 0
        icons_bytes = 0
        unused_count = 0
        unused_bytes = 0
        if self.paths.icons_dir.exists():
            for f in self.paths.icons_dir.glob("*.ico"):
                try:
                    sz = f.stat().st_size
                except OSError:
                    continue
                icons_count += 1
                icons_bytes += sz
                if f.name.startswith("pale_") and str(f.resolve()) not in referenced:
                    unused_count += 1
                    unused_bytes += sz

        backups_count = 0
        backups_bytes = 0
        if self.paths.backups_dir.exists():
            for f in self.paths.backups_dir.iterdir():
                if f.is_file():
                    try:
                        backups_bytes += f.stat().st_size
                        backups_count += 1
                    except OSError:
                        pass

        db_logs_bytes = 0
        for candidate in (
            self.paths.db_path,
            Path(f"{self.paths.db_path}-wal"),
            Path(f"{self.paths.db_path}-shm"),
            self.paths.settings_path,
        ):
            if candidate.exists() and candidate.is_file():
                try:
                    db_logs_bytes += candidate.stat().st_size
                except OSError:
                    pass
        if self.paths.logs_dir.exists():
            for f in self.paths.logs_dir.iterdir():
                if f.is_file():
                    try:
                        db_logs_bytes += f.stat().st_size
                    except OSError:
                        pass

        total = icons_bytes + backups_bytes + db_logs_bytes
        return StorageStats(
            icons_count=icons_count,
            icons_bytes=icons_bytes,
            unused_icons_count=unused_count,
            unused_icons_bytes=unused_bytes,
            backups_count=backups_count,
            backups_bytes=backups_bytes,
            db_logs_bytes=db_logs_bytes,
            total_bytes=total,
        )

    def cleanup_unused_icons(self) -> int:
        """Delete generated ``.ico`` files not referenced by active folders or undo/redo stacks."""
        referenced = self._referenced_ico_set()
        removed = 0
        if not self.paths.icons_dir.exists():
            return 0
        for ico_file in self.paths.icons_dir.glob("pale_*.ico"):
            try:
                if str(ico_file.resolve()) not in referenced:
                    ico_file.unlink(missing_ok=True)
                    removed += 1
            except OSError as exc:
                logger.debug("Could not remove unused icon %s: %s", ico_file, exc)
        return removed

    def optimize_storage(self) -> tuple[int, int]:
        """Prune unreferenced cached icons and compact SQLite WAL/database."""
        before = self.get_storage_stats().total_bytes
        removed = self.cleanup_unused_icons()
        try:
            self.db.optimize()
        except Exception as exc:
            logger.debug("Database optimization skipped: %s", exc)
        after = self.get_storage_stats().total_bytes
        freed = max(0, before - after)
        return removed, freed

    @staticmethod
    def _deduplicate_folders(folders: list[Path]) -> list[Path]:
        seen: set[str] = set()
        unique: list[Path] = []
        for f in folders:
            try:
                key = str(f.resolve()).lower()
            except OSError:
                key = str(f).lower()
            if key not in seen:
                seen.add(key)
                unique.append(f)
        return unique

    @staticmethod
    def _format_summary(verb: str, ok_count: int, fail_count: int) -> str:
        noun = "folder" if ok_count == 1 else "folders"
        if fail_count == 0:
            return f"{verb} {ok_count} {noun}."
        return f"{verb} {ok_count} {noun}; {fail_count} failed."
