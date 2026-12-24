"""Character gallery and explicit selection confirmation."""

from collections.abc import Callable, Iterable
import sqlite3

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPen, QPalette
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QRadioButton, QScrollArea, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from .characters import Character
from .task_store import MAX_PET_NAME


class PencilButton(QToolButton):
    """A theme-aware pencil icon, drawn without relying on a font glyph."""
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2 - 10, self.height() / 2 - 10)
        painter.setPen(QPen(self.palette().color(QPalette.ColorRole.ButtonText), 1.6,
                            Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath(QPointF(3, 17))
        path.lineTo(4, 12)
        path.lineTo(14, 2)
        path.lineTo(18, 6)
        path.lineTo(8, 16)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(11, 5), QPointF(15, 9))


class CharacterPicker(QFrame):
    applied = Signal()

    def __init__(self, characters: Iterable[Character], current: str | None,
                 select: Callable[[str], bool], parent: QWidget, *, name_for=None, rename=None):
        super().__init__(parent)
        self.setObjectName("taskCard")
        self.current = current
        self.selected: Character | None = None
        self.select = select
        self.name_for = name_for or (lambda character: character.name)
        self.rename = rename
        self.rename_target = None
        self.radios = {}
        self.pencils = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(13, 12, 13, 12)
        self.views = QStackedWidget()
        outer.addWidget(self.views)
        self.gallery = QWidget()
        layout = QVBoxLayout(self.gallery)
        layout.setContentsMargins(0, 0, 0, 0)
        self.views.addWidget(self.gallery)
        layout.addWidget(QLabel("Buddy Selection", objectName="taskHeading"))
        scroll = QScrollArea(objectName="taskScroll", widgetResizable=True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        grid_widget = QWidget(objectName="taskList")
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 4, 0)
        grid.setSpacing(10)
        scroll.setWidget(grid_widget)
        layout.addWidget(scroll, 1)

        self.error = QLabel(objectName="taskError", wordWrap=True)
        self.error.hide()
        layout.addWidget(self.error)
        self.confirm = QPushButton("Use selected character", objectName="taskSave", enabled=False, autoDefault=False)
        self.confirm.clicked.connect(self._confirm)
        layout.addWidget(self.confirm, alignment=Qt.AlignmentFlag.AlignRight)

        group = QButtonGroup(self)
        for index, character in enumerate(characters):
            card = QFrame(objectName="characterCard")
            card.setProperty("current", character.id == current)
            contents = QVBoxLayout(card)
            image = QLabel(alignment=Qt.AlignmentFlag.AlignHCenter)
            image.setPixmap(character.preview().scaled(62, 62, Qt.AspectRatioMode.KeepAspectRatio,
                                                        Qt.TransformationMode.SmoothTransformation))
            if self.rename is not None:
                image_row = QHBoxLayout()
                image_row.addSpacing(27)
                image_row.addWidget(image, 1)
                pencil = PencilButton(objectName="renameCharacter", autoRaise=True)
                pencil.setFixedSize(27, 27)
                pencil.setAccessibleName("Rename " + character.name)
                pencil.setToolTip("Rename " + character.name)
                pencil.clicked.connect(lambda checked=False, candidate=character: self._show_rename(candidate))
                image_row.addWidget(pencil, alignment=Qt.AlignmentFlag.AlignTop)
                contents.addLayout(image_row)
                self.pencils[character.id] = pencil
            else:
                contents.addWidget(image)
            radio = QRadioButton(self.name_for(character), accessibleDescription=character.description)
            radio.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            radio.setToolTip(self.name_for(character))
            self.radios[character.id] = radio
            radio.setObjectName(f"character-{character.id}")
            radio.setChecked(character.id == current)
            group.addButton(radio)
            contents.addWidget(radio)
            radio.toggled.connect(lambda checked, candidate=character: self._choose(candidate) if checked else None)
            description = QLabel(character.description, wordWrap=True, textFormat=Qt.TextFormat.PlainText)
            description.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            contents.addWidget(description)
            if character.id == current:
                contents.addWidget(QLabel("Current character", objectName="taskStatus"))
            contents.addStretch()
            grid.addWidget(card, index // 2, index % 2)
        for column in range(2):
            grid.setColumnStretch(column, 1)

        self.rename_page = QWidget()
        form = QVBoxLayout(self.rename_page)
        form.setContentsMargins(0, 0, 0, 0)
        form.addStretch()
        self.rename_heading = QLabel("Rename buddy", objectName="taskHeading", wordWrap=True,
                                     textFormat=Qt.TextFormat.PlainText)
        form.addWidget(self.rename_heading)
        self.rename_input = QLineEdit(maxLength=MAX_PET_NAME, accessibleName="New buddy name",
                                      placeholderText="Leave blank to restore default")
        form.addWidget(self.rename_input)
        self.rename_error = QLabel(objectName="taskError", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        form.addWidget(self.rename_error)
        buttons = QHBoxLayout()
        self.rename_cancel = QPushButton("Cancel", objectName="taskCancel", autoDefault=False)
        self.rename_save = QPushButton("Save name", objectName="taskSave", autoDefault=False)
        buttons.addWidget(self.rename_cancel, 1)
        buttons.addWidget(self.rename_save, 1)
        form.addLayout(buttons)
        form.addStretch()
        self.views.addWidget(self.rename_page)
        self.rename_cancel.clicked.connect(self.cancel_rename)
        self.rename_save.clicked.connect(self._save_rename)
        self.rename_input.returnPressed.connect(self._save_rename)

    def _show_rename(self, character):
        self.rename_target = character
        self.rename_heading.setText("Rename " + self.name_for(character))
        self.rename_input.setText(self.name_for(character))
        self.rename_error.clear()
        self.views.setCurrentWidget(self.rename_page)
        self.rename_input.setFocus()
        self.rename_input.selectAll()

    def cancel_rename(self):
        if self.rename_target is None:
            return False
        self.rename_target = None
        self.views.setCurrentWidget(self.gallery)
        return True

    def _save_rename(self):
        character = self.rename_target
        if character is None or self.rename is None:
            return
        try:
            self.rename(character, self.rename_input.text())
        except (ValueError, OSError, sqlite3.Error) as error:
            self.rename_error.setText(str(error))
            return
        label = self.name_for(character)
        self.radios[character.id].setText(label)
        self.radios[character.id].setToolTip(label)
        if self.selected and self.selected.id == character.id:
            self.confirm.setText("Use " + label)
        self.cancel_rename()

    def _choose(self, character: Character):
        self.selected = character
        self.confirm.setText(f"Use {self.name_for(character)}")
        self.confirm.setEnabled(character.id != self.current)
        self.error.hide()

    def _confirm(self):
        if self.selected is None or self.selected.id == self.current:
            return
        if self.select(self.selected.id):
            self.applied.emit()
        else:
            self.error.setText("Couldn't switch characters. Try again or choose another character.")
            self.error.show()
