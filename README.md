<div align="center">

<img src="pale/assets/pale_logo.svg" width="84" alt="Pale Logo" />

# Pale

**A lightweight Windows 11 folder customization utility.**

Customize folder colors, add vector badges, or apply custom icons directly in Windows File Explorer — without modifying system files, touching the Windows Registry, or requiring administrator privileges.

![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0067C0?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-PySide6%20Fluent-41CD52?style=flat-square&logo=qt&logoColor=white)
![Imaging](https://img.shields.io/badge/Imaging-Pillow-8C52FF?style=flat-square)
![Storage](https://img.shields.io/badge/Storage-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)

</div>

---

## Features

| Area | Capabilities |
| :--- | :--- |
| **Folder Selection** | Built-in local folder browser with quick-jump shortcuts (`Desktop`, `Documents`, `Downloads`, `Pictures`), drag-and-drop from the tree or File Explorer, multi-folder batch queue, and live current-icon inspection. |
| **Color Customization** | Interactive **HSV Color Wheel** with **Brightness** slider, synchronized **HEX** (`#RRGGBB`) and **RGB** (`0–255`) inputs, system color picker, and supersampled Windows 11 Fluent folder rendering. |
| **Custom Icons & Library** | 24 built-in monochrome SVG icons with category filter & search, plus external **PNG**, **JPG**, **SVG**, and **ICO** import with transparency preservation. Supports **Color Only**, **Folder Badge**, and **Replace Icon** modes with scale, padding, X/Y offset, and tint controls. |
| **Management & Safety** | Per-folder `desktop.ini` (`IconResource`) + Win32 attributes, automatic pre-customization backups, single/batch **Undo & Redo** (`Ctrl+Z` / `Ctrl+Y`), **Saved Presets**, **Recent Customizations** history, and moved/renamed folder relocation. |
| **Modern Fluent UI** | Collapsible navigation sidebar, real-time `136px` / `48px` / `24px` preview with light/dark backdrop toggle, and Light & Dark Fluent themes with native Windows 11 dark titlebar support. |

---

## How It Works

```mermaid
flowchart LR
    A["Select or Drop Folders"] --> B["Validate Safety<br/>(Block System & Root Dirs)"]
    B --> C["Snapshot Backup<br/>(desktop.ini & Attributes)"]
    C --> D["Render Fluent Icon<br/>& Multi-Size .ico"]
    D --> E["Update desktop.ini<br/>(UTF-16 LE + H/S/R Flags)"]
    E --> F["SHChangeNotify<br/>(Refresh File Explorer)"]
```

Pale uses standard per-folder `desktop.ini` metadata and persistent multi-resolution `.ico` assets stored in `%LOCALAPPDATA%\Pale\icons`, leaving all user files inside customized folders untouched.

---

<details>
<summary><strong>Project Architecture</strong> (click to expand)</summary>

```text
pale/
├── main.py                     # Application entry point
├── pale.spec                   # PyInstaller packaging spec
├── requirements.txt            # Python dependencies
├── pyproject.toml              # Project and pytest configuration
├── scripts/
│   ├── generate_app_icon.py    # Generates pale/assets/app_icon.ico from pale_logo.svg
│   └── build_exe.py            # Builds standalone Pale.exe
├── pale/
│   ├── __init__.py             # App name and version metadata
│   ├── app.py                  # QApplication bootstrap and crash logging
│   ├── assets/
│   │   ├── pale_logo.svg       # Pale brand SVG logo
│   │   ├── app_icon.ico        # Multi-resolution Windows app icon
│   │   └── icons/*.svg         # 24 built-in vector SVG symbols
│   ├── config/
│   │   ├── paths.py            # Persistent AppData/Pale path resolution
│   │   ├── settings.py         # JSON user preferences (theme, sidebar state)
│   │   └── palettes.py         # Default color constants and HEX/RGB helpers
│   ├── core/
│   │   ├── models.py           # CustomizationSpec, HistoryRecord, PresetRecord, etc.
│   │   ├── validators.py       # Guards against drive roots & protected Windows dirs
│   │   ├── backup_manager.py   # Snapshots and restores raw desktop.ini & attributes
│   │   ├── undo_manager.py     # Atomic single/batch Undo & Redo stack
│   │   └── customizer.py       # Orchestrates apply, restore, relocate, and cleanup
│   ├── db/
│   │   ├── database.py         # SQLite connection & schema (WAL mode)
│   │   ├── history_repo.py     # Managed folder state & audit log CRUD
│   │   └── preset_repo.py      # Saved preset CRUD
│   ├── icons/
│   │   ├── library.py          # Built-in SVG icon catalog & search
│   │   ├── svg_loader.py       # SVG rasterization via QtSvg (CairoSVG fallback)
│   │   ├── image_loader.py     # PNG/JPG/SVG/ICO loader preserving alpha & max ICO frame
│   │   ├── folder_renderer.py  # Supersampled Windows 11 Fluent folder generator
│   │   └── ico_writer.py       # Multi-resolution .ico writer & content-hashed cache
│   ├── windows/
│   │   ├── attributes.py       # Win32 GetFileAttributesW / SetFileAttributesW wrappers
│   │   ├── desktop_ini.py      # Encoding-aware, line-preserving desktop.ini updater
│   │   ├── shell_notify.py     # SHChangeNotify refresh & DWM dark titlebar
│   │   └── icon_reader.py      # Reads existing folder IconResource / IconFile
│   ├── ui/
│   │   ├── theme.py            # Windows 11 Light/Dark Fluent QSS & palette tokens
│   │   ├── main_window.py      # Main window, shortcuts, drag-and-drop, toast banner
│   │   └── widgets/            # Sidebar, Folder, Color, Icon, Preview, Presets, History, Settings
│   └── utils/
│       └── logging_setup.py    # Rotating file logger in %LOCALAPPDATA%\Pale\logs
└── tests/                      # Automated unit, integration, and UI smoke tests
```

</details>

---

## Key Technical Decisions

- **`desktop.ini` + `IconResource` over Registry Hacks:** Explorer reads a hidden system `desktop.ini` inside folders marked `Read-Only`. Setting `IconResource=<path>,0` customizes each folder cleanly with zero admin privileges or system-wide side effects.
- **Line-Preserving `desktop.ini` Parser:** Python's `configparser` strips comments, changes casing, and fails on `%` variables like `%SystemRoot%`. Pale's custom parser preserves unrelated sections (`[ViewState]`, `LocalizedResourceName`, comments) and writes UTF-16 LE with BOM.
- **Content-Hashed `.ico` Caching:** Explorer caches folder icons by `.ico` path. Naming generated files `pale_<hash16>.ico` gives each visual change a fresh path so `SHChangeNotify` updates Explorer reliably. Unused icons can be pruned from **Settings → Clean Up Unused Icons**.
- **Native `PySide6.QtSvg` Rendering:** Renders SVGs cleanly out of the box without requiring external GTK/Cairo DLLs on Windows (with `cairosvg` still supported as an optional fallback).
- **Non-Destructive Pre-Pale Backups:** Before modifying a folder for the first time, `BackupManager` snapshots any existing `desktop.ini` bytes and attributes into `%LOCALAPPDATA%\Pale\backups`. Re-editing keeps that original backup intact so **Restore Original Icon** always returns the true pre-Pale state.

---

## Quick Start (From Source)

### Prerequisites
- Windows 10 or Windows 11
- Python **3.12 or newer**

```powershell
# 1. Clone the repository and enter the directory
git clone https://github.com/0b1001-com/pale.git
cd pale

# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch Pale
python main.py
```

---

## Running Tests

```powershell
pytest -v
```

Tests run against isolated temporary folders and temporary `AppPaths` under pytest's `tmp_path`, so they never modify your personal directories or `%LOCALAPPDATA%\Pale`.

---

## Building Standalone `Pale.exe` (PyInstaller)

```powershell
# Install PyInstaller if not already installed
pip install pyinstaller

# Regenerate app_icon.ico and bundle dist\Pale.exe
python scripts\build_exe.py
```

The standalone executable is written to `dist\Pale.exe` and can be run on Windows without a Python installation.
