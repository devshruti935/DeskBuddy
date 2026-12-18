"""Character gallery and explicit selection confirmation."""

from collections.abc import Callable, Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QLabel, QPushButton,
    QRadioButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from .characters import Character


class CharacterPicker(QFrame):
    applied = Signal()

    def __init__(self, characters: Iterable[Character], current: str | None,
                 select: Callable[[str], bool], parent: QWidget):
        super().__init__(parent)
        self.setObjectName("taskCard")
        self.current = current
        self.selected: Character | None = None
        self.select = select
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.addWidget(QLabel("Character Collection", objectName="taskHeading"))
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
            contents.addWidget(image)
            radio = QRadioButton(character.name, accessibleDescription=character.description)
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

    def _choose(self, character: Character):
        self.selected = character
        self.confirm.setText(f"Use {character.name}")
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
