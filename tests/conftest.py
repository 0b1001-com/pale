"""Shared pytest fixtures for Pale tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pale.config.paths import AppPaths


@pytest.fixture(scope="session")
def qt_app():
    """Ensure a single offscreen Qt application exists for tests."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def app_paths(tmp_path: Path) -> AppPaths:
    """Provide isolated persistent directories inside pytest's temporary path."""
    paths = AppPaths.resolve(tmp_path / "pale_data")
    paths.ensure_dirs()
    return paths
