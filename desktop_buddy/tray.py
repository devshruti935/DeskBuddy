"""System tray controls; reminders and focus continue while the buddy is hidden."""
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon


class BuddyTray(QSystemTrayIcon):
    def __init__(self, controller, icon):
        super().__init__(icon, controller)
        self.controller = controller
        self.setToolTip("DeskBuddy")
        self.menu = QMenu(controller.window)
        self.menu.addAction("Open dashboard", controller._open_dashboard)
        self.visibility = self.menu.addAction("Hide buddy", self._toggle_visibility)
        self.pause_action = self.menu.addAction("Pause animation", self._toggle_pause)
        self.menu.addSeparator()
        self.menu.addAction("Exit DeskBuddy", QApplication.instance().quit)
        self.menu.aboutToShow.connect(self._refresh)
        self.setContextMenu(self.menu)
        self.activated.connect(self._activated)
        controller.background_focus_completed.connect(self._focus_completed)
        if self.isSystemTrayAvailable():
            self.show()

    def _refresh(self):
        self.visibility.setText("Show buddy" if self.controller.hidden else "Hide buddy")
        self.pause_action.setText("Resume animation" if self.controller.paused else "Pause animation")

    def _toggle_visibility(self):
        if self.controller.hidden:
            self.controller.show_buddy()
        else:
            self.controller.hide_buddy()
        self._refresh()

    def _toggle_pause(self):
        self.controller.set_paused(not self.controller.paused)
        self._refresh()

    def _activated(self, reason):
        if reason in (self.ActivationReason.Trigger, self.ActivationReason.DoubleClick):
            self.controller._open_dashboard()

    def _focus_completed(self):
        if self.isVisible():
            self.showMessage("DeskBuddy", "Focus session complete!", self.MessageIcon.Information, 5000)
