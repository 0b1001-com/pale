<div align="center">

<img src="pale/assets/pale_wordmark.svg" width="180" alt="Pale" />

<p><strong>A free, lightweight Windows folder customizer — no paywalls, no bloat.</strong></p>

![Platform](https://img.shields.io/badge/Windows-10%20%7C%2011-0067C0?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-black?style=flat-square)

<br />

<img src="docs/screenshots/file-explorer.png" width="820" alt="Customized folders in Windows 11 File Explorer" />

</div>

---

## Why Pale?

Pale started as a personal project I built mainly for my own use because I got tired of folder customization tools that feel clunky, overcrowded, or lock basic features behind a paywall.

It's **100% free and open-source** — no ads, no subscriptions, no background bloat, and no modifying Windows system files or the Registry. Just drag a folder in, style it, and move on.

---

## Features

- **Drag & Drop or Browse** — Drop a folder straight from File Explorer or click to browse.
- **Colors & Folder Styles** — Pick from 4 vector folder styles, use the live color spectrum, type a HEX code, or save custom swatches.
- **Text on Folders** — Add labels directly onto folder covers using bundled royalty-free Google Fonts (SIL OFL) with size and X/Y placement sliders.
- **Badges & Custom Images** — Choose from 24 built-in vector badges or import your own `PNG`, `JPG`, `SVG`, or `ICO` with scale, padding, offset, and tint controls.
- **Presets, History & Undo/Redo** — Save favorite styles as reusable presets, track edited folders, undo/redo changes, or restore the original Windows folder in one click.
- **Light & Dark Mode** — Minimal interface with a collapsible sidebar, crisp multi-resolution `.ico` generation (`16px`–`256px`), and lightweight SQLite storage.

---

## Screenshots

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Color & Folder Styles</strong><br />
      <img src="docs/screenshots/color-picker.png" alt="Color picker and folder styles" />
    </td>
    <td width="50%" align="center">
      <strong>Text on Folders</strong><br />
      <img src="docs/screenshots/add-text.png" alt="Adding text onto a folder" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Badges & Custom Colors</strong><br />
      <img src="docs/screenshots/add-badge.png" alt="Adding a badge and custom tint color" />
    </td>
    <td width="50%" align="center">
      <strong>Saved Presets</strong><br />
      <img src="docs/screenshots/save-preset.png" alt="Saved presets panel" />
    </td>
  </tr>
</table>

<div align="center">
  <strong>Dark Mode</strong><br />
  <img src="docs/screenshots/dark-mode.png" width="720" alt="Pale in Dark Mode" />
</div>

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.12+ |
| **Desktop UI & Vector/SVG Engine** | PySide6 (Qt 6 + `QtSvg` + `QPainter`) |
| **Image & `.ico` Processing** | Pillow + custom multi-size Windows `.ico` encoder |
| **Storage** | SQLite (history & presets) + JSON (settings) |
| **Windows Integration** | Win32 Shell APIs via `ctypes` (`desktop.ini`, `SHGetSetFolderCustomSettings`, `SHChangeNotify`) |
| **Packaging** | PyInstaller |

---

## Usage & Installation

### Just want to use Pale?
- Download `Pale.exe` from the **[Latest Release](https://github.com/0b1001-com/pale/releases/latest)** and double-click to run — no Python setup required. *(If Windows SmartScreen shows a prompt on first launch, click **More info → Run anyway**.)*
- Or build the standalone `.exe` locally from source:
  ```powershell
  pip install pyinstaller
  python scripts\build_exe.py
  ```
  Your executable will be created at `dist\Pale.exe`.

### Run from Source / Contribute
Want to contribute? Fork the repo, clone it, and run locally:

```powershell
git clone https://github.com/0b1001-com/pale.git
cd pale

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python main.py
```

Run the test suite with:

```powershell
pytest -v
```

---

## How It Works (Safe & Reversible)

Pale renders a crisp multi-resolution `.ico` into `%LOCALAPPDATA%\Pale\icons` and configures each folder's standard `desktop.ini` (`IconResource`) with normal Windows folder attributes — your actual files inside the folder are never touched, and no admin privileges are needed. Before the first change, Pale backs up the folder's original `desktop.ini` and attributes so **Restore Original** always reverts cleanly.

---

## Troubleshooting

### Folder icons look blurry in File Explorer?
Windows 11 sometimes caches a low-resolution fallback icon in its Explorer database (or degrades custom icons when the **Details pane** is open). If your customized folders start looking blurry:

1. In File Explorer, click **View → Show** and uncheck **Details pane**.
2. Clear the Windows icon cache in **Command Prompt** (`cmd`):
   ```cmd
   taskkill /f /im explorer.exe
   del /a /f /q "%localappdata%\Microsoft\Windows\Explorer\iconcache*"
   start explorer.exe
   ```

---

## License

Released under the **[MIT License](LICENSE)** — free to use, modify, fork, and share.
