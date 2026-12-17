"""Application bootstrap for Pale."""

from __future__ import annotations

import ctypes
import logging
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from pale import APP_NAME, APP_ORGANIZATION
from pale.config.paths import AppPaths, resource_path
from pale.config.settings import AppSettings
from pale.ui.fonts import load_bundled_fonts
from pale.ui.main_window import MainWindow
from pale.utils.logging_setup import setup_logging


def run_app(argv: list[str] | None = None) -> int:
    """Initialize logging, configuration, and run the PySide6 event loop."""
    paths = AppPaths.resolve()
    paths.ensure_dirs()
    logger = setup_logging(paths.logs_dir)

    def _excepthook(exc_type, exc_value, exc_tb) -> None:
        logger.critical("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _excepthook

    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "Pale.FolderCustomizer.App"
            )
        except Exception:
            pass

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ORGANIZATION)
    app.setStyle("Fusion")
    load_bundled_fonts()

    icon_file = resource_path("assets/app_icon.ico")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))

    settings = AppSettings.load(paths.settings_path)
    window = MainWindow(paths=paths, settings=settings)
    window.show()

    logging.getLogger("pale").info("Started %s", APP_NAME)
    return app.exec()
