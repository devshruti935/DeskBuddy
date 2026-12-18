"""Interactive task list inside the dashboard."""

import logging
import sqlite3
from datetime import date, datetime, timedelta
from html import escape

from PySide6.QtCore import QDate, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .task_store import MAX_TITLE_LENGTH, XP_PER_LEVEL, Progress, Task, TaskStore


class TaskPanel(QFrame):
    task_completed = Signal(bool)
    progress_changed = Signal(int, int)

    def __init__(self, store: TaskStore):
        super().__init__()
        self.store = store
        self.tasks: list[Task] = []
        self.buddy_progress: Progress | None = None
        self.editing_id: int | None = None
        self.pending_delete: Task | None = None
        self.reminder_task: Task | None = None
        self.setObjectName("taskCard")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(13, 12, 13, 12)
        self.views = QStackedWidget()
        outer.addWidget(self.views)
        self.list_page = QWidget()
        self.views.addWidget(self.list_page)
        layout = QVBoxLayout(self.list_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        buddy_summary = QHBoxLayout()
        self.level_text = QLabel(objectName="taskHeading")
        buddy_summary.addWidget(self.level_text, 1)
        self.streak_text = QLabel(objectName="taskStatus")
        buddy_summary.addWidget(self.streak_text)
        layout.addLayout(buddy_summary)

        buddy_row = QHBoxLayout()
        self.xp_bar = QProgressBar(textVisible=False, accessibleName="XP toward the next level")
        self.xp_bar.setRange(0, XP_PER_LEVEL)
        self.xp_bar.setFixedHeight(6)
        buddy_row.addWidget(self.xp_bar, 1)
        layout.addLayout(buddy_row)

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

        self.delete_page = QWidget()
        confirm = QVBoxLayout(self.delete_page)
        confirm.setContentsMargins(0, 0, 0, 0)
        confirm.setSpacing(10)
        confirm.addStretch()
        confirm.addWidget(QLabel("Delete task?", objectName="taskHeading"))
        self.delete_title = QLabel(objectName="taskTitle", wordWrap=True,
                                   textFormat=Qt.TextFormat.PlainText)
        confirm.addWidget(self.delete_title)
        confirm.addWidget(QLabel("This task will be permanently removed.",
                                 objectName="taskStatus", wordWrap=True))
        buttons = QHBoxLayout()
        self.delete_cancel = QPushButton("Cancel", objectName="taskCancel", autoDefault=False)
        self.delete_cancel.clicked.connect(self.cancel_delete)
        buttons.addWidget(self.delete_cancel, 1)
        self.delete_confirm = QPushButton("Delete task", objectName="taskDelete", autoDefault=False)
        self.delete_confirm.clicked.connect(self._confirm_delete)
        buttons.addWidget(self.delete_confirm, 1)
        confirm.addLayout(buttons)
        confirm.addStretch()
        self.views.addWidget(self.delete_page)

        self.reminder_page = QWidget()
        reminder = QVBoxLayout(self.reminder_page)
        reminder.setContentsMargins(0, 0, 0, 0)
        reminder.setSpacing(10)
        reminder.addWidget(QLabel("Task reminder", objectName="taskHeading"))
        self.reminder_title = QLabel(wordWrap=True, textFormat=Qt.TextFormat.PlainText, objectName="taskTitle")
        reminder.addWidget(self.reminder_title)
        quick = QHBoxLayout()
        self.reminder_presets = {}
        for minutes, text in ((15, "In 15 min"), (30, "In 30 min"), (60, "In 1 hour")):
            button = QPushButton(text, objectName="taskCancel", autoDefault=False)
            button.clicked.connect(lambda checked=False, value=minutes: self._reminder_in(value))
            quick.addWidget(button, 1)
            self.reminder_presets[minutes] = button
        reminder.addLayout(quick)

        date_row = QHBoxLayout()
        date_row.addWidget(QLabel("Date", objectName="taskStatus"))
        self.reminder_date = QDateEdit(calendarPopup=True, displayFormat="dd MMM yyyy",
                                       accessibleName="Reminder date")
        date_row.addWidget(self.reminder_date, 1)
        for days, text in ((0, "Today"), (1, "Tomorrow")):
            button = QPushButton(text, objectName="reminderDay", autoDefault=False)
            button.clicked.connect(lambda checked=False, value=days: self.reminder_date.setDate(
                QDate.currentDate().addDays(value)))
            date_row.addWidget(button)
        reminder.addLayout(date_row)

        time_row = QHBoxLayout()
        time_row.addWidget(QLabel("Time", objectName="taskStatus"))
        self.reminder_hour = QComboBox(accessibleName="Reminder hour")
        self.reminder_hour.addItems([str(hour) for hour in range(1, 13)])
        self.reminder_minute = QComboBox(accessibleName="Reminder minute")
        self.reminder_minute.addItems([f"{minute:02d}" for minute in range(60)])
        self.reminder_period = QComboBox(accessibleName="AM or PM")
        self.reminder_period.addItems(["AM", "PM"])
        for field in (self.reminder_hour, self.reminder_minute, self.reminder_period):
            time_row.addWidget(field, 1)
        reminder.addLayout(time_row)
        self.reminder_error = QLabel(objectName="taskError", wordWrap=True)
        reminder.addWidget(self.reminder_error)
        buttons = QHBoxLayout()
        self.reminder_save = QPushButton("Set reminder", objectName="taskSave", autoDefault=False)
        self.reminder_save.clicked.connect(self._save_reminder)
        self.reminder_remove = QPushButton("Remove", objectName="taskCancel", autoDefault=False)
        self.reminder_remove.clicked.connect(self._remove_reminder)
        self.reminder_cancel = QPushButton("Cancel", objectName="taskCancel", autoDefault=False)
        self.reminder_cancel.clicked.connect(self.cancel_reminder)
        for button in (self.reminder_save, self.reminder_remove, self.reminder_cancel):
            buttons.addWidget(button)
        reminder.addLayout(buttons)
        reminder.addStretch()
        self.views.addWidget(self.reminder_page)

    def reload(self) -> bool:
        try:
            self.tasks = self.store.list_tasks()
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Could not load tasks")
            self._show_error("Couldn't load tasks. Reopen the dashboard to retry.")
            return False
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
        return True

    def update_progress(self, today: date):
        completed = sum(task.completed_on == today for task in self.tasks)
        total = completed + sum(task.completed_on is None for task in self.tasks)
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(completed)
        self.progress_text.setText(f"{completed} of {total} done today" if total else "No tasks for today")
        self.progress_changed.emit(completed, total)
        self._update_buddy_progress(today)

    def _update_buddy_progress(self, today: date):
        try:
            self.buddy_progress = self.store.progress(today)
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Could not load buddy progress")
            self.buddy_progress = None
            self.level_text.setText("Progress unavailable")
            self.streak_text.clear()
            self.xp_bar.setValue(0)
            self.xp_bar.setToolTip("")
            return

        progress = self.buddy_progress
        self.level_text.setText(f"Level {progress.level} · {progress.xp} XP")
        self.streak_text.setText(f"{progress.streak}-day streak")
        level_xp = progress.xp % XP_PER_LEVEL
        self.xp_bar.setValue(level_xp)
        self.xp_bar.setToolTip(f"{level_xp} of {XP_PER_LEVEL} XP toward level {progress.level + 1}")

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
        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        text_column.addWidget(label)
        if task.reminder_at is not None:
            prefix = "Reminder shown" if task.reminder_notified else "Reminder"
            due = QLabel(f"{prefix}: {task.reminder_at:%d %b, %I:%M %p}", objectName="reminderTime",
                         textFormat=Qt.TextFormat.PlainText)
            due.setWordWrap(True)
            text_column.addWidget(due)
        row.addLayout(text_column, 1)

        actions = QToolButton(text="\u22ef", accessibleName=f"Actions for {task.title}")
        actions.setToolTip("Edit or delete task")
        actions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(actions)
        menu.addAction("Edit", lambda: self._edit(task))
        if task.completed_on is None:
            menu.addAction("Edit reminder" if task.reminder_at else "Set reminder",
                           lambda: self._show_reminder(task))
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
            reloaded = self.reload()
            if checked:
                all_done = reloaded and bool(self.tasks) and all(task.completed_on for task in self.tasks)
                self.task_completed.emit(all_done)
        else:
            self._missing_task()

    def _show_reminder(self, task: Task):
        self.reminder_task = task
        self.reminder_title.setText(task.title)
        self.reminder_error.clear()
        default = (datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0)
        due = task.reminder_at if task.reminder_at and task.reminder_at > datetime.now() else default
        self.reminder_date.setMinimumDate(QDate.currentDate())
        self._set_reminder_datetime(due)
        self.reminder_remove.setEnabled(task.reminder_at is not None)
        self.views.setCurrentWidget(self.reminder_page)
        self.reminder_date.setFocus()

    def cancel_reminder(self) -> bool:
        if self.reminder_task is None:
            return False
        self.reminder_task = None
        self.views.setCurrentWidget(self.list_page)
        return True

    def cancel_subpage(self) -> bool:
        return self.cancel_reminder() or self.cancel_delete()

    def _set_reminder_datetime(self, due: datetime):
        self.reminder_date.setDate(QDate(due.year, due.month, due.day))
        self.reminder_hour.setCurrentText(str(due.hour % 12 or 12))
        self.reminder_minute.setCurrentText(f"{due.minute:02d}")
        self.reminder_period.setCurrentIndex(int(due.hour >= 12))
        self.reminder_error.clear()

    def _reminder_in(self, minutes: int):
        due = datetime.now() + timedelta(minutes=minutes)
        if due.second or due.microsecond:
            due += timedelta(minutes=1)
        self._set_reminder_datetime(due.replace(second=0, microsecond=0))

    def _reminder_datetime(self) -> datetime:
        day = self.reminder_date.date().toPython()
        hour = int(self.reminder_hour.currentText()) % 12 + (12 if self.reminder_period.currentText() == "PM" else 0)
        return datetime(day.year, day.month, day.day, hour, int(self.reminder_minute.currentText()))

    def _save_reminder(self):
        due = self._reminder_datetime()
        if due <= datetime.now():
            self.reminder_error.setText("Choose a date and time in the future.")
            return
        self._change_reminder(due)

    def _remove_reminder(self):
        self._change_reminder(None)

    def _change_reminder(self, due):
        if self.reminder_task is None:
            return
        try:
            updated = self.store.set_reminder(self.reminder_task.id, due)
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Could not save task reminder")
            self.reminder_error.setText("Couldn't save the reminder. Try again.")
            return
        self.cancel_reminder()
        if updated:
            self.reload()
        else:
            self._missing_task()

    def _delete(self, task: Task):
        self.pending_delete = task
        self.delete_title.setText(task.title)
        self.views.setCurrentWidget(self.delete_page)
        self.delete_cancel.setFocus()

    def cancel_delete(self) -> bool:
        if self.pending_delete is None:
            return False
        self.pending_delete = None
        self.delete_title.clear()
        self.views.setCurrentWidget(self.list_page)
        return True

    def _confirm_delete(self):
        task = self.pending_delete
        if task is None:
            return
        self.cancel_delete()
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
