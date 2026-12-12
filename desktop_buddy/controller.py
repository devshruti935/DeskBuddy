"""Schedule autonomous states and own the single movement animation."""

from math import dist
from random import Random

from PySide6.QtCore import QEasingCurve, QObject, Property, QPropertyAnimation, QTimer, Qt
from PySide6.QtGui import QGuiApplication

from .behaviors import BUBBLE_SPACE, CLIPS, Behavior
from .dashboard import Dashboard
from .desktop import Area, Desktop
from .task_store import TaskStore
from .window import PetWindow


class PetController(QObject):
    def __init__(self, window: PetWindow, rng: Random, task_store: TaskStore):
        super().__init__(window)
        self.window = window
        self.rng = rng
        self._progress = 0.0
        self.start = self.end = (0, 0)
        self.jump_height = 0
        self.did_turn = False
        self.desktop = Desktop([])
        self._interacting = False
        self.dashboard = Dashboard(window.sprites, task_store)
        self.dashboard.dismissed.connect(self._dashboard_closed)
        window.destroyed.connect(self.dashboard.deleteLater)
        window.interaction_started.connect(self._hold)
        window.dragged.connect(self._drag_to)
        window.drag_finished.connect(self._resume)
        window.clicked.connect(self._open_dashboard)
        self.motion = QPropertyAnimation(self, b"progress", self)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.finished.connect(self._idle)
        self.next_behavior = QTimer(self, singleShot=True)
        self.next_behavior.timeout.connect(self._choose_behavior)
        self.repaint = QTimer(self, interval=16)
        self.repaint.setTimerType(Qt.TimerType.PreciseTimer)
        self.repaint.timeout.connect(self._render)
        self.speech = QTimer(self, singleShot=True)
        self.speech.timeout.connect(self._speak)
        self.layout_changed = QTimer(self, singleShot=True, interval=0)
        self.layout_changed.timeout.connect(self._reset_desktop)

        for screen in QGuiApplication.screens():
            self._watch_screen(screen)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._screen_added)
        app.screenRemoved.connect(self._queue_layout)

    def begin(self, screen):
        rect = screen.availableGeometry()
        self.window.move(rect.x() + rect.width() * 3 // 4, rect.y() + rect.height() * 3 // 4)
        self._reset_desktop()
        self.repaint.start()
        self.speech.start(self.rng.randint(4400, 8200))

    def _watch_screen(self, screen):
        screen.availableGeometryChanged.connect(self._queue_layout)
        screen.geometryChanged.connect(self._queue_layout)

    def _screen_added(self, screen):
        self._watch_screen(screen)
        self._queue_layout()

    def _queue_layout(self, *_):
        self.layout_changed.start()

    def _reset_desktop(self):
        areas = [
            Area(rect.x(), rect.y(), rect.width(), rect.height())
            for screen in QGuiApplication.screens()
            if (rect := screen.availableGeometry()).isValid()
        ]
        if not areas:
            self.motion.stop()
            self.next_behavior.stop()
            return
        self.desktop = Desktop(areas)
        self.motion.stop()
        point = self.window.pos().toTuple()
        self.window.move(*self.desktop.closest(point).fit(point))
        self._idle()
        if self.dashboard.isVisible():
            anchor, bounds = self._dashboard_placement()
            self.dashboard.reposition(anchor, bounds)

    def _hold(self):
        self._interacting = True
        self.motion.stop()
        self.next_behavior.stop()
        self.speech.stop()
        self.window.clear_bubble()
        self.window.set_behavior(Behavior.IDLE)

    def _drag_to(self, point):
        if self.desktop.areas:
            position = point.toTuple()
            self.window.move(*self.desktop.closest(position).fit(position))

    def _dashboard_placement(self):
        anchor = self.window.geometry().adjusted(0, BUBBLE_SPACE, 0, 0)
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        return anchor, screen.availableGeometry()

    def _open_dashboard(self):
        if self.dashboard.isVisible():
            return
        anchor, bounds = self._dashboard_placement()
        self.dashboard.open_at(anchor, bounds, self.window.facing)
        self.window.hide()
        self.repaint.stop()

    def _dashboard_closed(self):
        self.window.show()
        self._resume()

    def _resume(self):
        self._interacting = False
        self.repaint.start()
        self._idle()
        self.speech.start(self.rng.randint(4400, 8200))

    def _idle(self):
        self.window.set_behavior(Behavior.IDLE)
        if not self._interacting and self.desktop.areas:
            self.next_behavior.start(self.rng.randint(680, 2050))

    def _choose_behavior(self):
        if self.window.behavior is Behavior.LOOK:
            self._idle()
            return
        behavior = self.rng.choices(
            (Behavior.WALK, Behavior.RUN, Behavior.JUMP, Behavior.LOOK, Behavior.IDLE),
            weights=(45, 21, 16, 13, 5),
        )[0]
        if behavior is Behavior.IDLE:
            self._idle()
            return
        if behavior is Behavior.LOOK:
            self.did_turn = False
            self.window.set_behavior(behavior)
            clip = CLIPS[behavior]
            self.next_behavior.start(clip.frames * 1000 // clip.fps)
            return
        self._move(behavior)

    def _move(self, behavior):
        self.start = self.window.pos().toTuple()
        self.jump_height = 0
        if behavior is Behavior.JUMP:
            self.end, self.jump_height = self.desktop.jump(self.start, self.window.facing, self.rng)
            duration = CLIPS[behavior].frames * 1000 // CLIPS[behavior].fps
            easing = QEasingCurve.Type.Linear
        else:
            running = behavior is Behavior.RUN
            distance = self.rng.randint(165, 380) if running else self.rng.randint(65, 200)
            speed = self.rng.uniform(152, 230) if running else self.rng.uniform(52, 96)
            self.end = self.desktop.destination(self.start, distance, self.rng)
            duration = max(360, round(1000 * dist(self.start, self.end) / speed))
            easing = QEasingCurve.Type.InOutSine
        if self.start == self.end and self.jump_height == 0:
            self._idle()
            return
        if self.end[0] != self.start[0]:
            self.window.facing = 1 if self.end[0] > self.start[0] else -1
        self.window.set_behavior(behavior)
        self.motion.setDuration(duration)
        self.motion.setEasingCurve(easing)
        self.motion.start()

    @Property(float)
    def progress(self):
        return self._progress

    @progress.setter
    def progress(self, value):
        self._progress = value
        x, y = self.start
        ex, ey = self.end
        arc = 4 * self.jump_height * value * (1 - value)
        self.window.move(round(x + (ex - x) * value), round(y + (ey - y) * value - arc))

    def _render(self):
        if self.window.behavior is Behavior.LOOK:
            if not self.did_turn and self.window.frame_clock.elapsed() >= 650:
                self.window.facing *= -1
                self.did_turn = True
        self.window.update()

    def _speak(self):
        if self.window.sprites.is_custom:
            lines = {
                Behavior.IDLE: ("Pika Pika!", "Pika Chu!"),
                Behavior.WALK: ("Pika Pika!", "Off I go!"),
                Behavior.RUN: ("Pikaaa!", "Zoom!"),
                Behavior.JUMP: ("Pika Chu!", "Wheee!"),
                Behavior.LOOK: ("Pika?", "Hmm…"),
            }
        else:
            lines = {
                Behavior.IDLE: ("Hi there!", "Mochi!", "Little break?"),
                Behavior.WALK: ("Off I go!", "What’s over here?"),
                Behavior.RUN: ("Zoom!", "Here I go!"),
                Behavior.JUMP: ("Boing!", "Wheee!"),
                Behavior.LOOK: ("What’s that?", "Hmm…"),
            }
        self.window.say(self.rng.choice(lines[self.window.behavior]))
        self.speech.start(self.rng.randint(14000, 32000))
