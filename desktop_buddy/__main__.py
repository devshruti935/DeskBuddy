import argparse
import logging
import signal
import sys
from pathlib import Path
from random import Random


def main() -> int:
    parser = argparse.ArgumentParser(description="Animated desktop buddy with a compact dashboard")
    parser.add_argument("--sprites", type=Path, default=Path(__file__).resolve().parents[1] / "assets" / "sprites")
    parser.add_argument("--seed", type=int, help="Seed the behavior scheduler for repeatable testing")
    args = parser.parse_args()

    try:
        from PySide6.QtCore import QStandardPaths
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
    except ModuleNotFoundError as error:
        if error.name != "PySide6":
            raise
        parser.exit(1, "PySide6 is required. Run: python -m pip install -r requirements.txt\n")

    from .controller import PetController
    from .sprites import Sprites
    from .task_store import TaskStore
    from .window import PetWindow

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Desktop Buddy")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    window = PetWindow(Sprites(args.sprites))
    controller = PetController(window, Random(args.seed), TaskStore(data_dir / "tasks.sqlite3"))
    controller.begin(app.screenAt(QCursor.pos()) or app.primaryScreen())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
