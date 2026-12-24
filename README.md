<p align="center">
  <img src="website/assets/logo.png" alt="DeskBuddy logo" width="180">
</p>

<h1 align="center">DeskBuddy</h1>

<p align="center"><strong>Your desktop, with a little company.</strong></p>
<p align="center">An animated desktop companion that helps you stay organized, focused, and productive.</p>
<p align="center"><strong>Version 1.9 · Windows 10 / 11 · 64-bit</strong></p>

<p align="center">
  <a href="https://deskbuddy-seven.vercel.app/"><strong>Visit the DeskBuddy website &amp; download the app</strong></a>
</p>

---

## About DeskBuddy

DeskBuddy brings a little personality to your Windows desktop. Choose a companion that walks, runs, jumps, and keeps you company while you work or study. Click your buddy to open a simple productivity dashboard, or gently move your cursor over it to make floating hearts appear.

## Features

- **Animated desktop companions** — Five unique characters with their own animations and personalities.
- **Interaction** — Stroke any buddy with your cursor to see floating pink hearts.  Drag your buddy to a new spot, double-click to pin it in place or double-click again to roam.
- **Notes** - Create multiple titled notes with theme-matched preview cards, editing, deletion and automatic local saving.
- **Custom pet names** - Click a character's pencil icon in Settings > Customization > Buddy Selection to rename it within the dashboard; leave the name blank to reset it.
- **Movable dashboard** - Drag the buddy name at the top to move the dashboard. Drag the bottom-right corner to enlarge it, or shrink it back to the original 406 × 538 size. Position and size are remembered for the current app session.
- **Task management** — Add, edit, complete, and review tasks with a daily progress indicator.
- **Task reminders** — Choose quick presets (15 minutes, 30 minutes, or 1 hour) or set a custom date and time.
- **Focus sessions** — Set a countdown from 1 to 180 minutes, with quick 5-, 25-, and 50-minute presets. Pause, resume, or reset whenever you need.
- **Notification chimes** — Distinct sounds for task reminders and completed focus sessions.
- **Dashboard theme** — Choose light or dark mode, themes and custom accent colours in Settings > Customization > Dashboard Theme.
- **Data backup and restore** - Save a local SQLite backup of tasks, notes, settings and progress and restore it with a recovery copy.
- **App updates** - DeskBuddy checks its official website at launch and daily. Download and install only with your approval, or turn automatic checks off from the tray menu.
- **Windows startup** — Optionally launch DeskBuddy when you sign in.
- **Private and local** — No account required. Tasks and preferences are stored on your computer.

## Meet the buddies

| Miso | Bao | Nori | Puff | Pebble |
| :---: | :---: | :---: | :---: | :---: |
| <img src="website/assets/miso.png" width="110" alt="Miso the cat"> | <img src="website/assets/bao.png" width="110" alt="Bao the panda"> | <img src="website/assets/nori.png" width="110" alt="Nori the husky"> | <img src="website/assets/puff.png" width="110" alt="Puff the ghost"> | <img src="website/assets/pebble.png" width="110" alt="Pebble the penguin"> |
| Curious cat | Laid-back panda | Adventurous husky | Friendly ghost | Cheerful penguin |

Switch characters anytime from **Settings > Customization > Buddy Selection**. Your tasks and preferences stay with you.

## App preview

Screenshots from DeskBuddy v1.9 with sample tasks and notes. The Notes and Buddy Selection previews show an enlarged dashboard.

| Dashboard | Focus session | Task reminder |
| :---: | :---: | :---: |
| <img src="website/assets/dashboard.png" width="230" alt="DeskBuddy dashboard"> | <img src="website/assets/focus.png" width="230" alt="Active focus session with countdown"> | <img src="website/assets/reminder.png" width="230" alt="Task reminder editor"> |

| Notes | Buddy Selection | Dashboard Theme |
| :---: | :---: | :---: |
| <img src="website/assets/notes.png" width="230" alt="Notes preview cards on a resized dashboard"> | <img src="website/assets/buddy-selection.png" width="230" alt="Buddy Selection with rename pencil icons"> | <img src="website/assets/dashboard-theme.png" width="230" alt="Dashboard Theme with Lavender preview"> |

| Customization | Floating focus timer |
| :---: | :---: |
| <img src="website/assets/customization.png" width="230" alt="Customization menu with Buddy Selection and Dashboard Theme"> | <img src="website/assets/focus-buddy.png" width="156" alt="Focus countdown positioned above Miso"> |

## Download and installation

**[Open the DeskBuddy download website](https://deskbuddy-seven.vercel.app/)**

1. Open the website in your browser and click **Download for Windows**.
2. Run the downloaded `DeskBuddySetup.exe` installer and confirm installation.
3. Double-click the new **DeskBuddy** logo shortcut on your desktop.
4. Choose your favourite buddy and get started!

**System requirements:** Windows 10 or 11, 64-bit. No separate Python installation or administrator access is needed.

Close an older version before installing the update. Users on versions without the update manager must install the latest version manually once. After that, right-click the tray icon or buddy and choose **Check for updates**; automatic checks can be disabled from the same menu.

> The installer is unsigned, so Windows may display a publisher or SmartScreen warning. Only run it if you trust the source.


## How to use DeskBuddy

| Action | What happens |
| --- | --- |
| Click your buddy | Open the dashboard |
| Move your cursor gently over it | Pet it and see hearts float |
| Click and drag | Move the buddy |
| Double-click buddy | Pin in place or resume roaming |
| Click **Focus** | Start or manage your focus timer |
| Click **Notes** | Create or edit autosaved notes |
| Drag the buddy name at the top of the dashboard | Move the dashboard |
| Drag the bottom-right corner | Resize the dashboard |
| Settings > Customization > Buddy Selection > pencil icon | Choose a custom name |
| Open a task's three-dot menu | Edit, delete, or set a reminder |
| Press **Esc** or close the dashboard | Return to desktop roaming |
| Right-click your buddy | Exit DeskBuddy |

Focus sessions continue while the dashboard is closed or the buddy is hidden, as long as DeskBuddy is running. To back up or restore data, open **Settings** and choose **Back up data** or **Restore data**. Restore replaces current data, saves a recovery copy, and closes the app; reopen it afterward. Reminders that become due while the app is closed appear the next time you launch it.

## For developers

See [Development and build instructions](docs/DEVELOPMENT.md) for running from source, building the installer, and testing.
