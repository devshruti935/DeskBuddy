"""Create landing-page artwork from the actual DeskBuddy character packs and UI."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from desktop_buddy.characters import discover_characters
from desktop_buddy.dashboard import Dashboard
from desktop_buddy.task_store import TaskStore

ROOT = Path(__file__).resolve().parents[1]
def main():
    app = QApplication([])
    out = ROOT / "website" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    characters = discover_characters(ROOT / "assets" / "characters")
    for name, character in characters.items():
        if not character.preview().save(str(out / (name + ".png"))):
            raise RuntimeError("Could not save " + name)
    with TemporaryDirectory() as directory:
        store = TaskStore(Path(directory) / "tasks.sqlite3")
        first = store.add("Plan tomorrow's priorities")
        store.set_reminder(first, (datetime.now() + timedelta(hours=1)).replace(second=0,microsecond=0))
        store.add("Review my notes")
        item = store.add("Clear my inbox")
        store.set_completed(item, date.today())
        character = characters["miso"]
        dashboard = Dashboard(character.load_sprites(), store, characters, character)
        dashboard.tasks.reload()
        dashboard._update_date()
        dashboard.resize(406, 496)
        dashboard.panel.resize(406, 496)
        dashboard.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        dashboard.show()
        app.processEvents()
        if not dashboard.grab().save(str(out / "dashboard.png")):
            raise RuntimeError("Could not save dashboard preview")
        dashboard._toggle_focus()
        dashboard.focus_page.duration.setValue(25)
        app.processEvents()
        if not dashboard.grab().save(str(out / "focus.png")):
            raise RuntimeError("Could not save focus session preview")
        dashboard.settings_button.click()
        dashboard.tasks._show_reminder(dashboard.tasks.tasks[0])
        app.processEvents()
        if not dashboard.grab().save(str(out / "reminder.png")):
            raise RuntimeError("Could not save reminder preview")
        dashboard.hide()

if __name__ == "__main__":
    main()

