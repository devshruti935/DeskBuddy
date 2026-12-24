"""Capture the current DeskBuddy UI and character packs using isolated demo data."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from desktop_buddy.characters import discover_characters
from desktop_buddy.dashboard import Dashboard, DEFAULT_DASHBOARD_SIZE
from desktop_buddy.focus_overlay import FocusOverlay
from desktop_buddy.focus_session import FocusSession
from desktop_buddy.task_store import TaskStore
from desktop_buddy.window import PetWindow

ROOT = Path(__file__).resolve().parents[1]


def load_capture_fonts(app):
    # The offscreen Qt platform may not discover Windows system fonts itself.
    if "Segoe UI" not in QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for filename in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf", "seguisym.ttf", "arial.ttf"):
            if (fonts / filename).is_file():
                QFontDatabase.addApplicationFont(str(fonts / filename))
    if not QFontDatabase.families():
        raise RuntimeError("No fonts available; screenshots would have unreadable text")
    if "Segoe UI" in QFontDatabase.families():
        app.setFont(QFont("Segoe UI", 9))


def main():
    app = QApplication([])
    load_capture_fonts(app)
    out = ROOT / "website" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    characters = discover_characters(ROOT / "assets" / "characters")
    for name, character in characters.items():
        target = out / (name + ".png")
        if not target.exists() and not character.preview().save(str(target)):
            raise RuntimeError("Could not save " + name)

    def capture(widget, filename):
        app.processEvents()
        pixmap = widget.grab()
        if pixmap.isNull() or not pixmap.save(str(out / filename)):
            raise RuntimeError("Could not save " + filename)
        print(f"{filename}: {pixmap.width()} x {pixmap.height()}")

    with TemporaryDirectory() as directory:
        store = TaskStore(Path(directory) / "tasks.sqlite3")
        first = store.add("Plan tomorrow's priorities")
        store.set_reminder(first, (datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0))
        item = store.add("Clear my inbox")
        store.set_completed(item, date.today())
        store.add_note("Ideas for the week", "Make a list of small goals and take time to celebrate progress.")
        store.add_note("Reading list", "Finish the next chapter and jot down a few favourite quotes.")
        store.add_note("Work notes", "Review the project plan and prepare for the next meeting.")
        store.add_note("Weekend plans", "Visit a cafe, tidy the desk and spend some time outdoors.")
        character = characters["miso"]
        sprites = character.load_sprites()
        dashboard = Dashboard(sprites, store, characters, character)
        dashboard.tasks.reload()
        dashboard._update_date()
        dashboard.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)

        def size_dashboard(size):
            dashboard._expanded = QRect(0, 0, size.width(), size.height())
            dashboard.setGeometry(dashboard._expanded)
            dashboard._resize_panel()
            app.processEvents()

        size_dashboard(DEFAULT_DASHBOARD_SIZE)
        dashboard.show()
        capture(dashboard, "dashboard.png")
        dashboard._toggle_focus()
        # Use the real countdown at an example elapsed time rather than editing its label.
        now = [0.0]
        dashboard.focus_page.session = FocusSession(clock=lambda: now[0])
        dashboard.focus_page.start_button.click()
        now[0] = 378.0
        dashboard.focus_page._tick()
        capture(dashboard, "focus.png")

        pet = PetWindow(sprites)
        pet.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        pet.move(200, 200)
        pet.show()
        overlay = FocusOverlay()
        overlay.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        session = dashboard.focus_page.session
        overlay.render(session.state, session.display, dashboard.appearance, pet.geometry(),
                       session.seconds_left / session.duration)
        app.processEvents()
        # Capture both real windows in their actual relative positions, without desktop/user data.
        combined = pet.geometry().united(overlay.geometry())
        pixmap = QPixmap(combined.size())
        pixmap.fill(QColor("#eaf0fa"))
        painter = QPainter(pixmap)
        painter.drawPixmap(pet.pos() - combined.topLeft(), pet.grab())
        painter.drawPixmap(overlay.pos() - combined.topLeft(), overlay.grab())
        painter.end()
        if not pixmap.save(str(out / "focus-buddy.png")):
            raise RuntimeError("Could not save floating focus timer")
        overlay.hide()
        pet.hide()
        dashboard.focus_page.reset_button.click()
        dashboard.settings_button.click()
        dashboard.tasks._show_reminder(dashboard.tasks.tasks[0])
        capture(dashboard, "reminder.png")
        dashboard.tasks.cancel_subpage()

        # Use a legitimately enlarged dashboard for the two-column galleries.
        size_dashboard(QSize(506, 648))
        dashboard.notes_button.click()
        capture(dashboard, "notes.png")
        dashboard.settings_button.click()
        size_dashboard(DEFAULT_DASHBOARD_SIZE)
        dashboard._show_page(dashboard.settings_page)
        dashboard.customization_button.click()
        capture(dashboard, "customization.png")
        dashboard.buddy_selection_button.click()
        size_dashboard(QSize(560, 820))
        capture(dashboard, "buddy-selection.png")
        dashboard.settings_button.click()
        size_dashboard(DEFAULT_DASHBOARD_SIZE)
        dashboard.dashboard_theme_button.click()
        dashboard.theme_choice.setCurrentText("Lavender")
        capture(dashboard, "dashboard-theme.png")
        dashboard.hide()


if __name__ == "__main__":
    main()
