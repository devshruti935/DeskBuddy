"""A silent, non-modal notification for due task reminders."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QLabel, QListWidget, QPushButton, QVBoxLayout


class ReminderNotice(QDialog):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("reminderNotice")
        self.setWindowTitle("DeskBuddy reminders")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMinimumSize(300, 180)
        self.resize(340, 220)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Task reminders", objectName="taskHeading"))
        self.items = QListWidget(accessibleName="Due task reminders")
        self.items.setWordWrap(True)
        layout.addWidget(self.items, 1)
        dismiss = QPushButton("Dismiss", objectName="taskSave", autoDefault=False)
        dismiss.clicked.connect(self.reject)
        layout.addWidget(dismiss)
        self.finished.connect(lambda _: self.items.clear())

    def show_tasks(self, tasks, stylesheet, anchor):
        self.setStyleSheet(stylesheet)
        for task in tasks:
            self.items.addItem(task.title)
        if not self.isVisible():
            screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
            if screen:
                bounds = screen.availableGeometry()
                self.move(max(bounds.left(), bounds.right() - self.width() - 20),
                          bounds.top() + 20)
            self.show()
