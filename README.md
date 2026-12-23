<p align="center">
  <img src="website/assets/logo.png" alt="DeskBuddy logo" width="180">
</p>

<h1 align="center">DeskBuddy</h1>

<p align="center"><strong>Your desktop, with a little company.</strong></p>
<p align="center">An animated desktop companion that helps you stay organized, focused, and productive.</p>
<p align="center"><strong>Version 1.5 · Windows 10 / 11 · 64-bit</strong></p>

<p align="center">
  <a href="https://deskbuddy-seven.vercel.app/"><strong>Visit the DeskBuddy website &amp; download the app</strong></a>
</p>

---

## About DeskBuddy

DeskBuddy brings a little personality to your Windows desktop. Choose a companion that walks, runs, jumps, and keeps you company while you work or study. Click your buddy to open a simple productivity dashboard, or gently move your cursor over it to make floating hearts appear.

## Features

- **Animated desktop companions** — Five unique characters with their own animations and personalities.
- **Petting interaction** — Stroke any buddy with your cursor to see floating pink hearts.
- **Task management** — Add, edit, complete, and review tasks with a daily progress indicator.
- **Task reminders** — Choose quick presets (15 minutes, 30 minutes, or 1 hour) or set a custom date and time.
- **Focus sessions** — Set a countdown from 1 to 180 minutes, with quick 5-, 25-, and 50-minute presets. Pause, resume, or reset whenever you need.
- **Optional notification chimes** — Distinct sounds for task reminders and completed focus sessions. No character voices.
- **Custom appearance** — Choose light or dark mode, themes, custom accent colours, and reduced motion.
- **Desktop interaction** — Drag your buddy to a new spot, let it roam, or keep it in one place.
- **System tray (1.5)** - Open the dashboard, hide or show the buddy, pause or resume animation, and exit. Reminders and focus timers continue in the background.
- **Data backup and restore (1.5)** - Save a local SQLite backup of tasks, settings and progress and restore it with a recovery copy.
- **App updates (1.5)** - DeskBuddy checks its official website at launch and daily. Download and install only with your approval, or turn automatic checks off from the tray menu.
- **Single-instance protection (1.5)** - Prevent duplicate companions from opening for the same Windows profile.
- **Windows startup** — Optionally launch DeskBuddy when you sign in.
- **Private and local** — No account required. Tasks and preferences are stored on your computer.

## Meet the buddies

| Miso | Bao | Nori | Puff | Pebble |
| :---: | :---: | :---: | :---: | :---: |
| <img src="website/assets/miso.png" width="110" alt="Miso the cat"> | <img src="website/assets/bao.png" width="110" alt="Bao the panda"> | <img src="website/assets/nori.png" width="110" alt="Nori the husky"> | <img src="website/assets/puff.png" width="110" alt="Puff the ghost"> | <img src="website/assets/pebble.png" width="110" alt="Pebble the penguin"> |
| Curious cat | Laid-back panda | Adventurous husky | Friendly ghost | Cheerful penguin |

Switch characters anytime from **Settings → Character Collection**. Your tasks and preferences stay with you.

## App preview

| Dashboard | Focus session | Task reminder |
| :---: | :---: | :---: |
| <img src="website/assets/dashboard.png" width="230" alt="DeskBuddy dashboard"> | <img src="website/assets/focus.png" width="230" alt="Focus session timer"> | <img src="website/assets/reminder.png" width="230" alt="Task reminder editor"> |

## Download and installation

**[Open the DeskBuddy download website](https://deskbuddy-seven.vercel.app/)**

1. Open the website in your browser and click **Download for Windows**.
2. Run the downloaded `DeskBuddySetup.exe` installer and confirm installation.
3. Double-click the new **DeskBuddy** logo shortcut on your desktop.
4. Choose your favourite buddy and get started!

**System requirements:** Windows 10 or 11, 64-bit. No separate Python installation or administrator access is needed.

Close an older version before installing the update. Users on versions without the update manager must install 1.5 manually once. After that, right-click the tray icon or buddy and choose **Check for updates**; automatic checks can be disabled from the same menu. Version 1.5 installs separately and updates the desktop shortcut while preserving existing tasks and settings. If Windows startup points to an earlier installed DeskBuddy version, the installer attempts to update that entry. Re-running the 1.5 installer repairs the application and retains the previous installation as a rollback copy.

> The installer is unsigned, so Windows may display a publisher or SmartScreen warning. Only run it if you trust the source.

The download page is included locally in the `website` folder. Open `website/index.html` directly in a browser; the installer and assets must remain beside it. If you cloned only the source, the EXE must be built or supplied separately.

## How to use DeskBuddy

| Action | What happens |
| --- | --- |
| Click your buddy | Open the dashboard |
| Move your cursor gently over it | Pet it and see hearts float |
| Click and drag | Move the buddy |
| Click **Focus** | Start or manage your focus timer |
| Open a task's three-dot menu | Edit, delete, or set a reminder |
| Press **Esc** or close the dashboard | Return to desktop roaming |
| Right-click your buddy | Exit DeskBuddy |

Focus sessions continue while the dashboard is closed or the buddy is hidden, as long as DeskBuddy is running. To back up or restore data, open **Settings** and choose **Back up data** or **Restore data**. Restore replaces current data, saves a recovery copy, and closes the app; reopen it afterward. Reminders that become due while the app is closed appear the next time you launch it.

## For developers

See [Development and build instructions](docs/DEVELOPMENT.md) for running from source, building the installer, and testing.
