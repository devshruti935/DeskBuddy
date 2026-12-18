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
$env:QT_QPA_PLATFORM = 'windows'
.\.venv\Scripts\python.exe -m packaging.generate_site_assets
```

Launch the portable build using `dist\DesktopBuddy-next\Start-DesktopBuddy.cmd`. Keep the entire directory together. The installer is written to `website\DeskBuddySetup.exe`; open `website\index.html` locally or deploy the complete website folder to a static host that permits EXE downloads. The installer is not tracked by Git.

When releasing a new version, update the versioned install directory in `packaging/DeskBuddySetup.cs` and the version and download size displayed on the website and main README.

## Local data and character assets

Tasks and settings are stored in a SQLite database at `%LOCALAPPDATA%\Desktop Buddy\tasks.sqlite3`. To add or edit a character pack, see [the character pack guide](../assets/characters/README.md).

The roaming state machine schedules one behaviour at a time. Sprite animations use an elapsed clock and mirror when direction changes. The pet respects available monitor work areas. Cursor petting checks visible sprite pixels and emits temporary heart particles; mouse clicks and drags remain separate.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set `$env:QT_QPA_PLATFORM = 'windows'` before launching tests for the native Windows Qt platform. Qt integration tests skip when PySide6 is not installed.

For manual verification, launch the app, watch movement and speech bubbles, pet each character, drag the buddy to screen edges, and confirm dashboard, reminders, focus controls and settings work. Test across monitors if applicable.
