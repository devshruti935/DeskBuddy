"""Non-blocking update checks and user-approved installation."""
import logging
import os
from pathlib import Path
import queue
import sqlite3
import sys
import threading

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from . import __version__
from .update_client import check_release, download_release, UpdateCancelled, INSTALLER_URL


class UpdateManager(QObject):
    def __init__(self, controller, tray):
        super().__init__(controller)
        self.controller = controller
        self.tray = tray
        self.store = controller.task_store
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.manual = False
        self.progress = None
        self.offered = None
        self.enabled = sys.platform == "win32"
        tray.menu.insertSeparator(tray.menu.actions()[-1])
        self.check_action = self._action("Check for updates", lambda checked=False: self.check(manual=True))
        tray.menu.insertAction(tray.menu.actions()[-1], self.check_action)
        self.auto_action = self._action("Check automatically", self._toggle_auto)
        self.auto_action.setCheckable(True)
        tray.menu.insertAction(tray.menu.actions()[-1], self.auto_action)
        # Provide a fallback even if Windows hides the notification-area icon.
        controller.window.menu.insertAction(controller.window.menu.actions()[-1], self.check_action)
        controller.window.menu.insertAction(controller.window.menu.actions()[-1], self.auto_action)
        try:
            self.auto_action.setChecked(self.store.automatic_updates())
        except (OSError, sqlite3.Error):
            self.auto_action.setChecked(False)
        self.check_action.setEnabled(self.enabled)
        self.auto_action.setEnabled(self.enabled)
        self.poll = QTimer(self, interval=100)
        self.poll.timeout.connect(self._poll)
        self.schedule = QTimer(self, interval=24 * 60 * 60 * 1000)
        self.schedule.timeout.connect(self._automatic)
        self.schedule.start()
        QTimer.singleShot(8000, self._automatic)
        QApplication.instance().aboutToQuit.connect(self.cancel.set)

    def _action(self, text, callback):
        from PySide6.QtGui import QAction
        action = QAction(text, self)
        action.triggered.connect(callback)
        return action

    def _toggle_auto(self, checked):
        try:
            self.store.set_automatic_updates(checked)
        except (OSError, sqlite3.Error):
            self.auto_action.setChecked(not checked)
            QMessageBox.warning(None, "DeskBuddy updates", "Could not save the update preference.")

    def _automatic(self):
        if self.enabled and self.auto_action.isChecked():
            self.check(manual=False)

    def check(self, manual=True):
        if not self.enabled or self.busy:
            return
        self.manual = manual
        self._start("Checking for updates...", self._check_worker)

    def _start(self, label, worker):
        self.busy = True
        self.cancel.clear()
        self.check_action.setEnabled(False)
        self.check_action.setText(label)
        self.poll.start()
        threading.Thread(target=worker, daemon=True).start()

    def _check_worker(self):
        try:
            self.events.put(("release", check_release(__version__)))
        except Exception as error:
            self.events.put(("error", str(error)))

    def _download_worker(self, release):
        try:
            output = download_release(release, self.store.path.parent / "updates",
                                      lambda done, total: self.events.put(("progress", (done, total))), self.cancel.is_set)
            self.events.put(("downloaded", output))
        except UpdateCancelled:
            self.events.put(("cancelled", None))
        except Exception as error:
            self.events.put(("error", str(error)))

    def _finish(self):
        self.busy = False
        self.poll.stop()
        self.check_action.setEnabled(self.enabled)
        self.check_action.setText("Check for updates")
        if self.progress is not None:
            self.progress.hide()
            self.progress.deleteLater()
            self.progress = None

    def _poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                return
            if kind == "progress":
                if self.progress is not None:
                    done, total = value
                    self.progress.setValue(min(99, int(done * 100 / total)))
                continue
            was_download = self.progress is not None
            self._finish()
            if kind == "release":
                self._offer(value)
            elif kind == "downloaded":
                if self.cancel.is_set():
                    value.unlink(missing_ok=True)
                else:
                    self._install(value)
            elif kind == "error":
                if self.manual or was_download:
                    QMessageBox.warning(None, "DeskBuddy updates", "Could not complete the update.\n\n" + value)
                else:
                    logging.info("Automatic update check failed: %s", value)
            return

    def _offer(self, release):
        if release is None:
            if self.manual:
                QMessageBox.information(None, "DeskBuddy updates", "You already have the latest available version.")
            return
        if not self.manual and self.offered == release.version:
            return
        self.offered = release.version
        choice = QMessageBox.question(None, "DeskBuddy update available",
            f"Version {release.version} is available (you have {__version__}).\n\n"
            f"Download the {release.size / 1000000:.1f} MB installer from the official DeskBuddy website? "
            "Nothing will be installed until you approve.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if choice != QMessageBox.StandardButton.Yes:
            return
        self.progress = QProgressDialog("Downloading and verifying DeskBuddy update...", "Cancel", 0, 100)
        self.progress.setWindowTitle("DeskBuddy update")
        self.progress.setWindowModality(Qt.WindowModality.NonModal)
        self.progress.setAutoClose(False)
        self.progress.setAutoReset(False)
        self.progress.canceled.connect(self.cancel.set)
        self.progress.setValue(0)
        self.progress.show()
        self._start("Downloading update...", lambda: self._download_worker(release))

    def _install(self, path: Path):
        choice = QMessageBox.question(None, "Install DeskBuddy update?",
            "The download passed its integrity check. DeskBuddy will close and the Windows installer will open. "
            "Your tasks and preferences are preserved, but any active focus session ends. The installer is unsigned; "
            "Windows may show a publisher warning. Continue only if you trust this release.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if choice != QMessageBox.StandardButton.Yes:
            path.unlink(missing_ok=True)
            return
        try:
            # Preserve Windows' downloaded-file security prompt rather than bypassing it.
            with open(str(path) + ":Zone.Identifier", "w", encoding="ascii") as zone:
                zone.write("[ZoneTransfer]\nZoneId=3\nHostUrl=" + INSTALLER_URL + "\n")
            os.startfile(str(path), "open", arguments=f"--wait-for-pid {os.getpid()}")
        except OSError as error:
            QMessageBox.warning(None, "Update could not start", f"{error}\n\nYou can run the verified installer manually at:\n{path}")
            return
        QApplication.instance().quit()
