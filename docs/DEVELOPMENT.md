# DeskBuddy development

## Run from source

Use Windows with 64-bit Python 3.10 or later. In PowerShell, from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m desktop_buddy
```

Use `--seed 42` for repeatable movement or `--sprites "C:\path\to\sprites"` for a legacy sprite directory.

## Build the app and installer

Choose a new output folder for each portable build. The build script refuses to overwrite existing portable packages.

```powershell
.\.venv\Scripts\python.exe packaging\build_windows.py --output dist\DesktopBuddy-next
.\.venv\Scripts\python.exe packaging\build_installer.py --bundle dist\DesktopBuddy-next
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = (Get-Location).Path
.\.venv\Scripts\python.exe packaging\generate_site_assets.py
```

Launch the portable build using `dist\DesktopBuddy-next\Start-DesktopBuddy.cmd`. Keep the entire directory together. The installer and SHA-256 release manifest are written to `website\DeskBuddySetup.exe` and `website\update.json`; open `website\index.html` locally or deploy the complete website folder to a static host that permits EXE downloads. The download installer is tracked by Git in the website folder; use a separate output path to test an installer before replacing the release artifact.

When releasing a new version, update `__version__` in `desktop_buddy/__init__.py` and the version and download size displayed on the website and main README. The installer build uses the Python version value for its install directory. Close existing installed DeskBuddy instances before installation. A same-version repair stages and validates the new bundle before swapping folders and keeps the previous installation as a rollback copy; older version folders are not removed.

## Publishing updates

1. Set a higher numeric `__version__` in `desktop_buddy/__init__.py` (for example, `1.6` or `1.5.1`).
2. Build a fresh portable bundle and installer using the commands above. The installer build reads the bundled version and automatically generates `website/update.json` containing the exact installer size and SHA-256 checksum.
3. Update version and size labels in the website and README, then deploy the complete `website` folder to the existing official HTTPS host (`https://deskbuddy-seven.vercel.app/`). Publish the installer and manifest in the same deployment; never edit the checksum manually.
4. Users with the updater receive a prompt at startup or when they choose **Check for updates**. They must approve download and installation. Versions without the updater need one manual installation first.

For staging, pass `--output dist/DeskBuddySetup-test.exe --manifest dist/update-test.json` to `build_installer.py`. Test the bundle and manifest before copying them to the website. The updater uses a fixed HTTPS origin, rejects redirects, and verifies the exact length and SHA-256 checksum; the checksum is not a digital signature, and installers remain unsigned. Protect the hosting and release accounts. Test a live update on a clean Windows test profile before publishing broadly.

## Local data and character assets

Tasks and settings are stored in a SQLite database at `%LOCALAPPDATA%\Desktop Buddy\tasks.sqlite3`. A lock file in the same folder prevents duplicate launches. Use Settings to back up or restore this database; a pre-restore recovery snapshot is stored alongside it. To add or edit a character pack, see [the character pack guide](../assets/characters/README.md).

The roaming state machine schedules one behaviour at a time. Sprite animations use an elapsed clock and mirror when direction changes. The pet respects available monitor work areas. Cursor petting checks visible sprite pixels and emits temporary heart particles; mouse clicks and drags remain separate.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set `$env:QT_QPA_PLATFORM = 'windows'` before launching tests for the native Windows Qt platform. Qt integration tests skip when PySide6 is not installed.

For manual verification, launch the app, watch movement and speech bubbles, pet each character, drag the buddy to screen edges, and confirm dashboard, reminders, focus controls and settings work. Test across monitors if applicable.
