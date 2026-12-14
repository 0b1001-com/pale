"""Rotating file and console logging setup for Pale."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(logs_dir: Path, level: int = logging.INFO) -> logging.Logger:
    """Configure application-wide logging with a rotating file handler.

    Args:
        logs_dir: Directory where ``pale.log`` will be written.
        level: Logging level for the root ``pale`` logger.

    Returns:
        The configured ``pale`` root logger.
    """
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "pale.log"

    logger = logging.getLogger("pale")
    logger.setLevel(level)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger
