import argparse
import logging
import signal
import sqlite3
import sys
from pathlib import Path
from random import Random


def main() -> int:
    parser = argparse.ArgumentParser(description="Animated desktop buddy with a compact dashboard")
    parser.add_argument("--sprites", type=Path, help="Use a legacy sprite strip directory for this launch")
    parser.add_argument("--seed", type=int, help="Seed the behavior scheduler for repeatable testing")
    args = parser.parse_args()

    try:
        from PySide6.QtCore import QLockFile, QStandardPaths
        from PySide6.QtGui import QCursor, QIcon
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ModuleNotFoundError as error:
        if error.name != "PySide6":
            raise
        parser.exit(1, "PySide6 is required. Run: python -m pip install -r requirements.txt\n")

    from .characters import DEFAULT_CHARACTER_ID, FALLBACK_CHARACTER, discover_characters
    from .controller import PetController
    from .sprites import Sprites
    from .task_store import TaskStore
    from .window import PetWindow

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Desktop Buddy")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    data_dir.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data_dir / "deskbuddy.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if lock.error() == QLockFile.LockError.LockFailedError:
            QMessageBox.information(None, "DeskBuddy", "DeskBuddy is already running. Look for it in the system tray.")
        else:
            QMessageBox.warning(None, "DeskBuddy", "Could not lock the local data folder. Check its permissions.")
        return 1
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    store = TaskStore(data_dir / "tasks.sqlite3")
    assets = Path(__file__).resolve().parents[1] / "assets"
    app.setWindowIcon(QIcon(str(assets / "branding" / "DeskBuddy.ico")))
    characters = discover_characters(assets / "characters")
    try:
        selected = store.selected_character()
    except (OSError, sqlite3.Error):
        logging.exception("Could not read character preference")
        selected = None
    default_sprites = assets / "sprites"
    if args.sprites is not None or (selected is None and any(default_sprites.glob("*.png"))):
        sprites = Sprites(args.sprites if args.sprites is not None else default_sprites)
        character = None
    else:
        character = characters.get(selected) or characters.get(DEFAULT_CHARACTER_ID) or FALLBACK_CHARACTER
        try:
            sprites = character.load_sprites()
        except ValueError:
            logging.exception("Could not load the saved character")
            character = FALLBACK_CHARACTER
            sprites = character.load_sprites()
    window = PetWindow(sprites)
    controller = PetController(window, Random(args.seed), store, characters=characters, character=character)
    controller.begin(app.screenAt(QCursor.pos()) or app.primaryScreen())
    window.show()
    from .tray import BuddyTray
    tray = BuddyTray(controller, app.windowIcon())
    from .updater import UpdateManager
    updater = UpdateManager(controller, tray)
    try:
        return app.exec()
    finally:
        tray.hide()
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())
