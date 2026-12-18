"""Dashboard focus page with silent controls and time-accurate countdown."""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QAbstractSpinBox, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSpinBox, QVBoxLayout

from .focus_session import FocusSession


class FocusPanel(QFrame):
    state_changed = Signal(str, str)
    completed = Signal()

    def __init__(self):
        super().__init__(objectName="taskCard")
        self.session = FocusSession()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        heading = QLabel("Focus session", objectName="taskHeading")
        layout.addWidget(heading)

        self.countdown = QLabel(alignment=Qt.AlignmentFlag.AlignCenter,
                                objectName="focusCountdown", accessibleName="Focus time remaining")
        layout.addStretch(1)
        layout.addWidget(self.countdown)
        self.status = QLabel(alignment=Qt.AlignmentFlag.AlignCenter, objectName="taskStatus", wordWrap=True)
        layout.addWidget(self.status)
        self.progress = QProgressBar(textVisible=False, accessibleName="Focus session progress")
        self.progress.setFixedHeight(7)
        layout.addWidget(self.progress)

        duration_row = QHBoxLayout()
        duration_row.addWidget(QLabel("Duration"))
        self.duration = QSpinBox(minimum=1, maximum=180, value=25, suffix=" min",
                                 accessibleName="Focus duration in minutes")
        self.duration.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        duration_row.addWidget(self.duration, 1)
        layout.addLayout(duration_row)
        presets = QHBoxLayout()
        self.presets = []
        for minutes in (5, 25, 50):
            button = QPushButton(f"{minutes} min", objectName="taskCancel", autoDefault=False)
            button.clicked.connect(lambda checked=False, value=minutes: self.duration.setValue(value))
            presets.addWidget(button, 1)
            self.presets.append(button)
        layout.addLayout(presets)

        controls = QHBoxLayout()
        self.start_button = QPushButton("Start", objectName="taskSave", autoDefault=False)
        self.reset_button = QPushButton("Reset", objectName="taskCancel", autoDefault=False)
        controls.addWidget(self.start_button, 2)
        controls.addWidget(self.reset_button, 1)
        layout.addLayout(controls)
        layout.addStretch(1)

        self.duration.valueChanged.connect(self._change_duration)
        self.start_button.clicked.connect(self._toggle)
        self.reset_button.clicked.connect(self._reset)
        self.timer = QTimer(self, interval=200)
        self.timer.timeout.connect(self._tick)
        self._render()

    def _change_duration(self, minutes):
        self.session.set_duration(minutes)
        self._render()

    def _toggle(self):
        if self.session.state == "running":
            completed = self.session.pause()
            self.timer.stop()
            self._render()
            if completed:
                self.completed.emit()
        else:
            self.session.start()
            self.timer.start()
            self._render()

    def _reset(self):
        self.timer.stop()
        self.session.reset()
        self._render()

    def _tick(self):
        completed = self.session.tick()
        if completed:
            self.timer.stop()
        self._render()
        if completed:
            self.completed.emit()

    def _render(self):
        session = self.session
        state = session.state
        self.countdown.setText(session.display)
        self.status.setText({
            "ready": "Choose a duration and start.",
            "running": "Focus time — your buddy is here.",
            "paused": "Paused",
            "complete": "Focus session complete!",
        }[state])
        self.progress.setRange(0, session.duration)
        self.progress.setValue(session.duration - session.seconds_left)
        self.start_button.setText({"ready": "Start", "running": "Pause", "paused": "Resume",
                                   "complete": "Start again"}[state])
        self.reset_button.setEnabled(state != "ready")
        self.duration.setEnabled(state not in ("running", "paused"))
        for preset in self.presets:
            preset.setEnabled(self.duration.isEnabled())
        self.state_changed.emit(state, session.display)
