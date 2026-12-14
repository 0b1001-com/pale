"""Helper script to generate the app icon and package Pale with PyInstaller."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def main() -> int:
    icon_script = ROOT_DIR / "scripts" / "generate_app_icon.py"
    subprocess.run([sys.executable, str(icon_script)], check=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT_DIR / "pale.spec")]
    return subprocess.call(cmd, cwd=str(ROOT_DIR))


if __name__ == "__main__":
    raise SystemExit(main())
