# Desktop Buddy

A small animated companion for the Windows desktop. It walks, runs, jumps, pauses to look around, and occasionally shows a speech bubble. The transparent, frameless window stays above normal applications and starts on the monitor under the pointer. Right-click the pet to exit, or press Ctrl+C in the terminal that launched it.

Click the pet to expand its dashboard and see the current day, date, and animated portrait. Close it with the × button or Esc to resume roaming. Drag the pet to move it to a different spot on the desktop.

The included character is Mochi, an original honey-colored rabbit used as the animated placeholder. It comes with separate multi-frame clips for each state. You can supply your own authorized Pikachu sprite strips through the [sprite guide](assets/sprites/README.md).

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

## How it moves

- A state machine schedules one behavior at a time. Walking and running use randomized destinations and speeds with eased starts and stops. Jumping follows a bounded arc.
- The renderer advances sprite frames from an elapsed clock and mirrors them when the pet changes direction. The look-around clip pauses and turns the pet before it resumes roaming.
- The pet uses each monitor’s available work area, including taskbar offsets. It can cross adjacent displays where the full window fits across a continuous seam. Disjoint or incompatible layouts keep it on its current display. Display changes trigger a fresh bounds check.
- Speech starts after roughly 4–8 seconds, then appears every 14–32 seconds. Lines depend on the current behavior and each bubble fades away after about three seconds.

## Verify the desktop buddy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover movement bounds, monitor seams, sprite and timer wiring, dashboard interactions, and task editing, completion, daily progress, and SQLite persistence. Tests that need PySide6 skip if it is unavailable. To run against the native Windows Qt platform, set `$env:QT_QPA_PLATFORM = 'windows'` before launching the tests.

For a Windows desktop check, launch the buddy, place a normal application window underneath it, and watch a few movement and speech cycles. Click while the buddy is moving and verify that the panel opens. Close it with Esc or the × button and check that roaming resumes. Try dragging it to a screen edge and use right-click to exit. On a multi-monitor setup, start it from each display and check that it stays inside the work areas.

Stage 3 includes the task list and SQLite persistence. Stage 4 adds pet reactions and voice clips.
