"""Interactive task list inside the dashboard."""

import logging
import sqlite3
from datetime import date
from html import escape

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .task_store import MAX_TITLE_LENGTH, Task, TaskStore


class TaskPanel(QFrame):
    def __init__(self, store: TaskStore):
        super().__init__()
        self.store = store
        self.tasks: list[Task] = []
        self.editing_id: int | None = None
        self.setObjectName("taskCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(8)
        summary = QHBoxLayout()
        summary.addWidget(QLabel("Today's tasks", objectName="taskHeading"), 1)
        self.progress_text = QLabel(objectName="taskStatus")
        summary.addWidget(self.progress_text)
        layout.addLayout(summary)

        self.progress = QProgressBar(textVisible=False, accessibleName="Today's task progress")
        self.progress.setFixedHeight(6)
        layout.addWidget(self.progress)

        entry = QHBoxLayout()
        entry.setSpacing(6)
        self.title = QLineEdit(placeholderText="Add a task", accessibleName="Task name")
        self.title.setMaxLength(MAX_TITLE_LENGTH)
        self.title.returnPressed.connect(self._save)
        entry.addWidget(self.title, 1)
        self.save_button = QPushButton("Add", objectName="taskSave", autoDefault=False)
        self.save_button.clicked.connect(self._save)
        entry.addWidget(self.save_button)
        self.cancel_button = QPushButton("Cancel", objectName="taskCancel", autoDefault=False)
        self.cancel_button.clicked.connect(self._reset_editor)
        self.cancel_button.hide()
        entry.addWidget(self.cancel_button)
        layout.addLayout(entry)

        self.error = QLabel(objectName="taskError", wordWrap=True)
        self.error.hide()
        layout.addWidget(self.error)

        self.scroll = QScrollArea(objectName="taskScroll", widgetResizable=True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(64)
        content = QWidget(objectName="taskList")
        self.list_layout = QVBoxLayout(content)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(5)
        self.list_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        self.scroll.setWidget(content)
        layout.addWidget(self.scroll, 1)

    def reload(self):
        try:
            self.tasks = self.store.list_tasks()
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Could not load tasks")
            self._show_error("Couldn't load tasks. Reopen the dashboard to retry.")
            return
        self.error.hide()
        scrollbar = self.scroll.verticalScrollBar()
        previous_position = scrollbar.value()
        while item := self.list_layout.takeAt(0):
            widget = item.widget()
            if widget:
                widget.hide()
                widget.deleteLater()

        self._add_section("Pending", "No pending tasks.", [t for t in self.tasks if t.completed_on is None])
        self._add_section("Completed", "No completed tasks yet.", [t for t in self.tasks if t.completed_on is not None])
        self.list_layout.addStretch()
        self.list_layout.activate()
        scrollbar.setValue(previous_position)
        self.update_progress(date.today())

    def update_progress(self, today: date):
        completed = sum(task.completed_on == today for task in self.tasks)
        total = completed + sum(task.completed_on is None for task in self.tasks)
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(completed)
        self.progress_text.setText(f"{completed} of {total} done today" if total else "No tasks for today")

    def _add_section(self, heading: str, empty_message: str, tasks: list[Task]):
        self.list_layout.addWidget(QLabel(heading, objectName="taskSection"))
        if not tasks:
            self.list_layout.addWidget(QLabel(empty_message, objectName="taskEmpty"))
        for task in tasks:
            self.list_layout.addWidget(self._make_row(task))

    def _make_row(self, task: Task) -> QFrame:
        frame = QFrame(objectName="taskRow")
        frame.setProperty("taskId", task.id)
        row = QHBoxLayout(frame)
        row.setContentsMargins(7, 4, 5, 4)
        row.setSpacing(7)
        checkbox = QCheckBox(accessibleName=task.title)
        checkbox.setChecked(task.completed_on is not None)
        checkbox.setToolTip("Move to Pending" if task.completed_on else "Mark as completed")
        checkbox.toggled.connect(lambda checked: self._set_completed(task.id, checkbox, checked))
        row.addWidget(checkbox)

        style = "completedTitle" if task.completed_on else "taskTitle"
        label = QLabel(task.title, objectName=style, textFormat=Qt.TextFormat.PlainText)
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        label.setWordWrap(True)
        label.setToolTip(f"<qt>{escape(task.title)}</qt>")
        row.addWidget(label, 1)

        actions = QToolButton(text="\u22ef", accessibleName=f"Actions for {task.title}")
        actions.setToolTip("Edit or delete task")
        actions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(actions)
        menu.addAction("Edit", lambda: self._edit(task))
        menu.addAction("Delete", lambda: self._delete(task))
        actions.setMenu(menu)
        row.addWidget(actions)
        return frame

    def _edit(self, task: Task):
        self.error.hide()
        self.editing_id = task.id
        self.title.setText(task.title)
        self.save_button.setText("Save")
        self.cancel_button.show()
        self.title.setFocus()
        self.title.selectAll()

    def _reset_editor(self):
        self.editing_id = None
        self.error.hide()
        self.title.clear()
        self.save_button.setText("Add")
        self.cancel_button.hide()
        self.title.setFocus()

    def _save(self):
        text = self.title.text()
        try:
            if self.editing_id is None:
                self.store.add(text)
            elif not self.store.rename(self.editing_id, text):
                self._reset_editor()
                self._missing_task()
                return
        except ValueError as error:
            self._show_error(str(error))
            return
        except (sqlite3.Error, OSError):
            self._save_error()
            return
        self._reset_editor()
        self.reload()

    def _set_completed(self, task_id: int, checkbox: QCheckBox, checked: bool):
        try:
            updated = self.store.set_completed(task_id, date.today() if checked else None)
        except (sqlite3.Error, OSError):
            with QSignalBlocker(checkbox):
                checkbox.setChecked(not checked)
            self._save_error()
            return
        if updated:
            self.reload()
        else:
            self._missing_task()

    def _delete(self, task: Task):
        box = QMessageBox(self)
        box.setWindowTitle("Delete task")
        box.setIcon(QMessageBox.Icon.Question)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f'Delete "{task.title}"?')
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        if box.exec() != QMessageBox.StandardButton.Yes:
            return
        try:
            deleted = self.store.delete(task.id)
        except (sqlite3.Error, OSError):
            self._save_error()
            return
        if self.editing_id == task.id:
            self._reset_editor()
        if deleted:
            self.reload()
        else:
            self._missing_task()

    def _missing_task(self):
        self.reload()
        self._show_error("That task is no longer available.")

    def _save_error(self):
        logging.exception("Could not save task changes")
        self._show_error("Couldn't save the change. Try again.")

    def _show_error(self, message: str):
        self.error.setText(message)
        self.error.show()
