"""Validation guards preventing unsafe writes to drive roots or protected system folders."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROTECTED_TOP_DIRS = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    "recovery",
    "perflogs",
    "boot",
    "efi",
}


@dataclass(frozen=True)
class ValidationResult:
    """Result of validating a folder target."""

    valid: bool
    reason: str = ""


def _system_root_paths() -> list[Path]:
    roots: list[Path] = []
    for env_key in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        val = os.environ.get(env_key)
        if val:
            try:
                roots.append(Path(val).resolve())
            except OSError:
                pass
    return roots


def validate_folder_target(folder_path: Path) -> ValidationResult:
    """Check whether ``folder_path`` is a safe, writable user directory."""
    try:
        resolved = folder_path.resolve()
    except OSError as exc:
        return ValidationResult(False, f"Cannot resolve path: {exc}")

    if not resolved.exists():
        return ValidationResult(False, "Folder does not exist.")
    if not resolved.is_dir():
        return ValidationResult(False, "Selected item is not a folder.")

    # Reject drive roots such as C:\ or UNC shares \\server\share
    if resolved == resolved.parent or not resolved.name:
        return ValidationResult(False, "Drive roots cannot be customized.")

    # Reject protected Windows system directories and their children
    parts_lower = [part.lower() for part in resolved.parts]
    if len(parts_lower) >= 2 and parts_lower[1] in PROTECTED_TOP_DIRS:
        return ValidationResult(False, f"Protected system folder cannot be modified: {resolved}")

    for sys_root in _system_root_paths():
        try:
            if resolved == sys_root or sys_root in resolved.parents:
                return ValidationResult(False, f"Protected system folder cannot be modified: {resolved}")
        except OSError:
            continue

    # Check whether directory is writable
    if not os.access(resolved, os.W_OK):
        return ValidationResult(False, "Folder is not writable (permission denied).")

    return ValidationResult(True, "")
