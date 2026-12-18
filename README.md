# Desktop Buddy

A small animated companion for the Windows desktop. It walks, runs, jumps, and occasionally shows a speech bubble. The transparent, frameless window stays above normal applications and starts on the monitor under the pointer. Right-click the pet to exit, or press Ctrl+C in the terminal that launched it.

Click the pet to expand its dashboard and see the current day, date, and animated portrait. Close it with the × button or Esc to resume roaming. Drag the pet to move it to a different spot on the desktop. Gently move your cursor back and forth over the pet without pressing a mouse button to see floating hearts.

Miso the cat is the default pet. You can select another pet in Character Collection.

## Install and run

Use 64-bit Python 3.10 or later. Open PowerShell in the project folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m desktop_buddy
```

For a repeatable sequence, pass `--seed 42`. To use a different sprite directory, pass `--sprites "C:\path\to\sprites"`.

## Tasks

- Enter a task and press **Enter** or click **Add**.
- Check a task to move it to **Completed**. Uncheck it to put it back in **Pending**.
- Open a task's three-dot menu to **Edit** or **Delete** it.
- Daily progress includes all pending tasks and tasks completed today. Older completions stay visible in **Completed**.

The app automatically stores tasks in the local SQLite database at `%LOCALAPPDATA%\Desktop Buddy\tasks.sqlite3` on Windows.

## Task reminders

Open a pending task's three-dot menu and choose **Set reminder**. Choose In 15 min, In 30 min, or In 1 hour, or set a date and time using the hour/minute and AM/PM controls, then save. The same menu lets you edit or remove it. A dismissible task reminder appears even while your buddy is roaming. Reminders due while the app is closed appear the next time DeskBuddy starts. Completing or deleting a task cancels its reminder.

## Focus sessions

Click **Focus** in the dashboard to open the countdown timer. Pick 5, 25 or 50 minutes, or enter any duration from 1 to 180 minutes. Start, pause, resume or reset the session. The timer continues running while the dashboard is closed, and the pet displays a completion message. A session lasts only while DeskBuddy is running.

By default, task reminders and focus completion play separate custom MP3 alerts from `assets/notifications` when the files are available (see that directory for exact names). The Windows notification chime is the fallback. To keep all notifications silent, turn off **Play reminder and focus chime** in Settings. Voice clips and other sound effects are not included.

## XP, levels, and streaks

Earn 10 XP the first time you complete a task and level up every 50 XP. The streak counts consecutive days with a first-time task completion. Yesterday's streak stays active until the end of today, giving you time to extend it.

Existing completed tasks count toward progress. Reopening or deleting a completed task preserves the XP and streak history it already earned.

## Reactions

The pet reacts to clicks, cheers when you finish a task, and celebrates after you finish the last pending task. While roaming, the pet sometimes offers encouragement.

## Settings and Windows startup

Open **Settings** on the dashboard to enable **Start Desktop Buddy when I sign in to Windows**. Startup is off by default and applies to your Windows account. Keep the app in a permanent folder before enabling it. If you move the app, switch startup off and on again to update its path. Switch startup off before removing the app.

## Character Collection

Open **Settings → Character Collection** to preview the pets. Select a card's radio button and click **Use** to switch the desktop pet and dashboard portrait. The chosen pet is remembered when you restart, and your tasks, XP, and streaks carry over. Enable **Keep buddy in one place** in Settings to stop autonomous travel while keeping drag-and-drop and idle activities.

The `--sprites` option still opens a legacy strip directory for that launch. To add a pet to the permanent collection, follow the [character pack guide](assets/characters/README.md).

## Dashboard appearance

Open **Settings → Appearance** to preview a theme, pick Light or Dark mode, or choose a custom accent with the hue slider or a hex value. Click **Apply** to save. **Back** or **Esc** restores the saved appearance. The header always shows the local date and daily task progress. Choose the written or compact date format, and turn the digital clock on if you want it. **Reduce motion** simplifies transitions and sprite motion and skips autonomous running and jumping.

## Build the Windows app

On Windows, with the project environment set up, run:

```powershell
.\.venv\Scripts\python.exe packaging\build_windows.py
```

Open `dist\DesktopBuddy\Start-DesktopBuddy.cmd` to launch. Keep the whole `DesktopBuddy` folder together. It includes Python, Qt, and the assets the app uses. To keep an existing build, pass `--output dist\DesktopBuddy-next`.

## How it moves

- A state machine schedules one behavior at a time. Walking and running use randomized destinations and speeds with eased starts and stops. Jumping follows a bounded arc.
- The renderer advances sprite frames from an elapsed clock and mirrors them when the pet changes direction.
- The pet uses each monitor’s available work area, including taskbar offsets. It can cross adjacent displays where the full window fits across a continuous seam. Disjoint or incompatible layouts keep it on its current display. Display changes trigger a fresh bounds check.
- Speech starts after roughly 4–8 seconds, then appears every 14–32 seconds. Lines depend on the current behavior and each bubble fades away after about three seconds.

## Verify the desktop buddy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover movement, dashboard interactions, task persistence, completion reactions, speech bubbles, and settings. Tests that need PySide6 skip if it is unavailable. To run against the native Windows Qt platform, set `$env:QT_QPA_PLATFORM = 'windows'` before launching the tests.

For a Windows desktop check, launch the buddy, place a normal application window underneath it, and watch a few movement and speech cycles. Click while the buddy is moving and verify that the panel opens. Close it with Esc or the × button and check that roaming resumes. Try dragging it to a screen edge and use right-click to exit. On a multi-monitor setup, start it from each display and check that it stays inside the work areas.

## Download website

Open `website/index.html` in a browser. The static site is designed to be kept together with its `assets` folder and `DeskBuddySetup.exe`. Upload the complete folder to a static web host that permits EXE downloads if you want to make the page public.

To generate the installer and refresh the screenshots on Windows:

```powershell
.\.venv\Scripts\python.exe packaging\build_windows.py --output dist\DesktopBuddy-release
.\.venv\Scripts\python.exe packaging\build_installer.py --bundle dist\DesktopBuddy-release
$env:QT_QPA_PLATFORM = 'windows'
.\.venv\Scripts\python.exe -m packaging.generate_site_assets
```

The 64-bit installer bundles Python, Qt and the character assets and extracts the app to the current user's LocalAppData folder. It is not code-signed; Windows may display a publisher warning. The installer creates a DeskBuddy desktop shortcut with the DeskBuddy logo, so you can reopen the app with a double-click. Version 1.4 installs separately from older versions and refreshes the desktop shortcut. Exit the old app before running the updated installer; existing local tasks and settings are retained.
