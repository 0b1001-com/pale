"""Executable entry point for Pale."""

from __future__ import annotations

import sys

from pale.app import run_app


if __name__ == "__main__":
    raise SystemExit(run_app(sys.argv))
