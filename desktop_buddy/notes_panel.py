"""Theme-matched note cards and a local, autosaving note editor."""
import sqlite3

from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QScrollArea,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from .task_store import MAX_NOTE_TITLE


class NoteCard(QPushButton):
    def __init__(self, note):
        super().__init__(objectName="noteCard", autoDefault=False)
        self.setAccessibleName("Open note: " + note.title)
        self.setToolTip(note.title)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(126)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 10, 11, 10)
        layout.setSpacing(6)
        title = QLabel(note.title, objectName="noteCardTitle", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        title.setFixedHeight(36)
        preview = " ".join(note.body.split())
        if len(preview) > 120:
            preview = preview[:117].rstrip() + "..."
        body = QLabel(preview or "Empty note", objectName="noteCardPreview", wordWrap=True,
                      textFormat=Qt.TextFormat.PlainText, alignment=Qt.AlignmentFlag.AlignTop)
        body.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        for label in (title, body):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(label)


class NotesPanel(QFrame):
    def __init__(self, store):
        super().__init__(objectName="taskCard")
        self.store = store
        self.note_id = None
        self.dirty = False
        self.cards = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(7)
        self.views = QStackedWidget()
        layout.addWidget(self.views)

        self.gallery = QWidget()
        gallery_layout = QVBoxLayout(self.gallery)
        gallery_layout.setContentsMargins(0, 0, 0, 0)
        gallery_layout.setSpacing(7)
        header = QHBoxLayout()
        header.addWidget(QLabel("Notes", objectName="taskHeading"), 1)
        self.add_button = QPushButton("+ New", objectName="taskCancel", autoDefault=False)
        header.addWidget(self.add_button)
        gallery_layout.addLayout(header)
        self.scroll = QScrollArea(objectName="taskScroll", widgetResizable=True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid_container = QWidget(objectName="taskList")
        self.grid = QGridLayout(self.grid_container)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.grid_container)
        gallery_layout.addWidget(self.scroll, 1)
        self.gallery_status = QLabel("", objectName="taskStatus", wordWrap=True)
        gallery_layout.addWidget(self.gallery_status)
        self.views.addWidget(self.gallery)

        self.detail = QWidget()
        detail_layout = QVBoxLayout(self.detail)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(7)
        detail_header = QHBoxLayout()
        self.back_button = QPushButton("< All notes", objectName="taskCancel", autoDefault=False)
        self.edit_button = QPushButton("Edit", objectName="taskSave", autoDefault=False)
        detail_header.addWidget(self.back_button, 1)
        detail_header.addWidget(self.edit_button)
        detail_layout.addLayout(detail_header)
        self.title = QLineEdit(placeholderText="Note title", maxLength=MAX_NOTE_TITLE, accessibleName="Note title")
        detail_layout.addWidget(self.title)
        self.editor = QPlainTextEdit(placeholderText="Write your notes here...", accessibleName="Note content")
        self.editor.setMinimumHeight(55)
        detail_layout.addWidget(self.editor, 1)
        bottom = QHBoxLayout()
        self.status = QLabel("", objectName="taskStatus", wordWrap=True)
        bottom.addWidget(self.status, 1)
        self.delete_button = QPushButton("Delete", objectName="taskDelete", autoDefault=False)
        bottom.addWidget(self.delete_button)
        detail_layout.addLayout(bottom)
        self.views.addWidget(self.detail)
        self.pending_delete = None
        self.delete_page = QWidget()
        confirm = QVBoxLayout(self.delete_page)
        confirm.setContentsMargins(0, 0, 0, 0)
        confirm.addStretch()
        confirm.addWidget(QLabel("Delete note?", objectName="taskHeading"))
        self.delete_title = QLabel(objectName="taskTitle", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        confirm.addWidget(self.delete_title)
        confirm.addWidget(QLabel("This will permanently delete the note.", objectName="taskStatus", wordWrap=True))
        self.delete_error = QLabel(objectName="taskError", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        confirm.addWidget(self.delete_error)
        buttons = QHBoxLayout()
        self.delete_cancel = QPushButton("Cancel", objectName="taskCancel", autoDefault=False)
        self.delete_confirm = QPushButton("Delete note", objectName="taskDelete", autoDefault=False)
        buttons.addWidget(self.delete_cancel, 1)
        buttons.addWidget(self.delete_confirm, 1)
        confirm.addLayout(buttons)
        confirm.addStretch()
        self.views.addWidget(self.delete_page)
        self.delete_cancel.clicked.connect(self.cancel_delete)
        self.delete_confirm.clicked.connect(self._confirm_delete)

        self.save_timer = QTimer(self, singleShot=True, interval=400)
        self.save_timer.timeout.connect(self.save)
        self.title.textChanged.connect(self._changed)
        self.editor.textChanged.connect(self._changed)
        self.add_button.clicked.connect(self._add)
        self.back_button.clicked.connect(self.reload)
        self.edit_button.clicked.connect(self._toggle_edit)
        self.delete_button.clicked.connect(self._delete)
        self.reload()

    def _changed(self, *_):
        if self.note_id is not None:
            self.dirty = True
            self.status.setText("Saving...")
            self.save_timer.start()

    def save(self):
        self.save_timer.stop()
        if not self.dirty or self.note_id is None:
            return True
        try:
            if not self.store.update_note(self.note_id, self.title.text(), self.editor.toPlainText()):
                raise ValueError("Note no longer exists.")
        except (sqlite3.Error, OSError, ValueError) as error:
            self.status.setText(f"Not saved: {error}")
            return False
        self.dirty = False
        self.status.setText("Saved locally")
        return True

    def reload(self):
        if not self.save():
            return
        try:
            notes = self.store.list_notes()
        except (sqlite3.Error, OSError):
            self.gallery_status.setText("Couldn't load notes.")
            return
        self.note_id = None
        self.pending_delete = None
        self.cards.clear()
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for index, note in enumerate(notes):
            card = NoteCard(note)
            card.clicked.connect(lambda checked=False, key=note.id: self.open_note(key))
            self.grid.addWidget(card, index // 2, index % 2)
            self.cards[note.id] = card
        rows = (len(notes) + 1) // 2
        self.grid_container.setMinimumHeight(rows * 126 + max(0, rows - 1) * 8)
        self.gallery_status.setText("" if notes else "Create a note to get started.")
        self.gallery_status.setVisible(not notes)
        self.views.setCurrentWidget(self.gallery)

    def open_note(self, note_id, editing=False):
        if not self.save():
            return
        try:
            note = next((note for note in self.store.list_notes() if note.id == note_id), None)
        except (sqlite3.Error, OSError):
            self.gallery_status.setText("Couldn't open note.")
            self.gallery_status.show()
            return
        if note is None:
            self.reload()
            return
        self.note_id = note.id
        self.dirty = False
        with QSignalBlocker(self.title), QSignalBlocker(self.editor):
            self.title.setText(note.title)
            self.editor.setPlainText(note.body)
        self.status.setText("Saved locally")
        self.views.setCurrentWidget(self.detail)
        self._set_editing(editing)
        if editing:
            self.title.setFocus()
            self.title.selectAll()

    def _set_editing(self, editing):
        self.title.setReadOnly(not editing)
        self.editor.setReadOnly(not editing)
        self.edit_button.setText("Done" if editing else "Edit")

    def _toggle_edit(self):
        if self.editor.isReadOnly():
            self._set_editing(True)
            self.editor.setFocus()
        elif self.save():
            self._set_editing(False)

    def _add(self):
        if not self.save():
            return
        try:
            self.open_note(self.store.add_note(), editing=True)
        except (sqlite3.Error, OSError, ValueError):
            self.gallery_status.setText("Couldn't create note.")
            self.gallery_status.show()

    def _delete(self):
        if self.note_id is None or not self.save():
            return
        self.pending_delete = self.note_id
        self.delete_title.setText(self.title.text().strip() or "Untitled note")
        self.delete_error.clear()
        self.views.setCurrentWidget(self.delete_page)
        self.delete_cancel.setFocus()

    def cancel_delete(self):
        if self.pending_delete is None:
            return False
        self.pending_delete = None
        self.views.setCurrentWidget(self.detail)
        return True

    def _confirm_delete(self):
        if self.pending_delete is None:
            return
        try:
            self.store.delete_note(self.pending_delete)
        except (sqlite3.Error, OSError):
            self.delete_error.setText("Couldn't delete note. Try again.")
            return
        self.save_timer.stop()
        self.dirty = False
        self.note_id = None
        self.pending_delete = None
        self.reload()
