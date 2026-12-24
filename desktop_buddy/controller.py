"""Schedule autonomous states and own the single movement animation."""

import logging
import sqlite3
from datetime import datetime
from math import dist
from random import Random

from PySide6.QtCore import QEasingCurve, QObject, Property, QPropertyAnimation, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication

from .behaviors import BUBBLE_SPACE, CLIPS, Behavior
from .characters import Character
from .dashboard import Dashboard
from .focus_overlay import FocusOverlay
from .desktop import Area, Desktop
from .reminder_notice import ReminderNotice
from .notification import play_alert
from .task_store import TaskStore
from .window import PetWindow


class PetController(QObject):
    background_focus_completed = Signal()

    def __init__(self, window: PetWindow, rng: Random, task_store: TaskStore, *,
                 characters: dict[str, Character] | None = None, character: Character | None = None):
        super().__init__(window)
        self.window = window
        self.rng = rng
        self._progress = 0.0
        self.start = self.end = (0, 0)
        self.jump_height = 0
        self.desktop = Desktop([])
        self._interacting = False
        self.hidden = False
        self.paused = False
        self.task_store = task_store
        self.characters = characters if characters is not None else {}
        self.character = character
        self.stationary = False
        self.focusing = False
        self.dashboard = Dashboard(window.sprites, task_store, self.characters, character)
        self.focus_overlay = FocusOverlay()
        window.destroyed.connect(self.focus_overlay.deleteLater)
        self.reminder_notice = ReminderNotice()
        window.destroyed.connect(self.reminder_notice.deleteLater)
        self.reminder_timer = QTimer(self, interval=5000)
        self.reminder_timer.timeout.connect(self._check_reminders)
        self._set_reduced_motion(self.dashboard.saved_appearance.reduced_motion)
        self.dashboard.motion_preference_changed.connect(self._set_reduced_motion)
        try:
            self.stationary = task_store.stationary()
        except (sqlite3.Error, OSError):
            logging.exception("Could not load movement preference")
        self._update_pin_tooltip()
        self.dashboard.character_requested.connect(self._select_character)
        self.dashboard.tasks.task_completed.connect(self._react_to_completion)
        self.dashboard.focus_page.completed.connect(self._focus_completed)
        self.dashboard.dismissed.connect(self._dashboard_closed)
        window.destroyed.connect(self.dashboard.deleteLater)
        window.interaction_started.connect(self._hold)
        window.dragged.connect(self._drag_to)
        window.drag_finished.connect(self._resume)
        window.clicked.connect(self._open_dashboard)
        window.double_clicked.connect(self._toggle_stationary)
        self.motion = QPropertyAnimation(self, b"progress", self)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.finished.connect(self._idle)
        self.next_behavior = QTimer(self, singleShot=True)
        self.next_behavior.timeout.connect(self._choose_behavior)
        self.repaint = QTimer(self, interval=16)
        self.repaint.setTimerType(Qt.TimerType.PreciseTimer)
        self.repaint.timeout.connect(self.window.update)
        self.speech = QTimer(self, singleShot=True)
        self.speech.timeout.connect(self._speak)
        self.layout_changed = QTimer(self, singleShot=True, interval=0)
        self.layout_changed.timeout.connect(self._reset_desktop)
        self.dashboard.focus_page.state_changed.connect(self._focus_state_changed)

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
        self.reminder_timer.start()
        self._check_reminders()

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
        if self.focusing:
            self.focus_overlay.relocate(self.window.geometry())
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
            if self.focusing:
                self.focus_overlay.relocate(self.window.geometry())

    def _dashboard_placement(self):
        anchor = self.window.geometry().adjusted(0, BUBBLE_SPACE, 0, 0)
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        return anchor, screen.availableGeometry()

    def _open_dashboard(self):
        if self.dashboard.isVisible():
            self.dashboard.activateWindow()
            return
        self.hidden = False
        self._hold()
        anchor, bounds = self._dashboard_placement()
        self.dashboard.open_at(anchor, bounds, self.window.facing)
        self.window.hide()
        self.repaint.stop()

    def _dashboard_closed(self):
        if not self.hidden:
            self.window.show()
            self._resume()
        else:
            self._interacting = False

    def hide_buddy(self):
        self.hidden = True
        self._hold()
        self.repaint.stop()
        self.window.hide()
        if self.dashboard.isVisible():
            self.dashboard.dismiss()

    def show_buddy(self):
        self.hidden = False
        if self.dashboard.isVisible():
            self.dashboard.dismiss()
        else:
            self.window.show()
            self._resume()

    def set_paused(self, paused: bool):
        self.paused = paused
        if paused:
            self.motion.stop()
            self.next_behavior.stop()
            self.speech.stop()
            self.repaint.stop()
            self.window.clear_bubble()
            self.window.set_behavior(Behavior.IDLE)
        elif not self.hidden and not self.dashboard.isVisible():
            self._resume()

    def _select_character(self, character_id: str):
        character = self.characters.get(character_id)
        if character is None:
            return
        try:
            sprites = character.load_sprites()
            self.task_store.set_selected_character(character_id)
        except (ValueError, sqlite3.Error, OSError):
            logging.exception("Could not switch to character %s", character_id)
            return
        self.character = character
        self.window.sprites = sprites
        self.window.clear_bubble()
        self.window.set_behavior(self.window.behavior)
        self.dashboard.show_character(character, sprites)

    def _update_pin_tooltip(self):
        action = "unpin" if self.stationary else "pin"
        self.window.setToolTip(f"Click for dashboard. Double-click to {action} your buddy.")

    def _toggle_stationary(self):
        desired = not self.stationary
        self._set_stationary(desired)
        self._resume()
        if not self.focusing and self.stationary == desired:
            self.window.say("Pinned!" if desired else "Roaming!")

    def _set_stationary(self, enabled: bool):
        try:
            self.task_store.set_stationary(enabled)
        except (sqlite3.Error, OSError):
            logging.exception("Could not save movement preference")
            return
        self.stationary = enabled
        self._update_pin_tooltip()
        if enabled:
            self.motion.stop()
            self.next_behavior.stop()
        self._idle()

    def _set_reduced_motion(self, enabled: bool):
        self.window.reduced_motion = enabled
        self.window.update()

    def _react_to_completion(self, all_done: bool):
        if all_done:
            self.dashboard.react(Behavior.CELEBRATE, "All tasks done!")
        else:
            self.dashboard.react(Behavior.HAPPY, "Nice work!")

    def _check_reminders(self, now=None):
        try:
            tasks = self.task_store.claim_due_reminders(now or datetime.now())
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Could not check task reminders")
            return
        if not tasks:
            return
        anchor = self.dashboard.geometry().center() if self.dashboard.isVisible() else self.window.geometry().center()
        self.reminder_notice.show_tasks(tasks, self.dashboard.styleSheet(), anchor)
        self._play_completion_alert("reminder")
        if self.dashboard.isVisible():
            self.dashboard.tasks.reload()
        elif not self.hidden and not self.paused and not self.focusing:
            self.window.say("Task reminder!")
            self.speech.start(self.rng.randint(14000, 32000))

    def _play_completion_alert(self, kind):
        if self.dashboard.alert_sound_enabled:
            play_alert(kind)

    def _focus_state_changed(self, state, display):
        active = state in ("running", "paused")
        changed = active != self.focusing
        self.focusing = active
        if active and changed:
            self.motion.stop()
            self.next_behavior.stop()
            self.speech.stop()
            self.window.clear_bubble()
            self.window.set_behavior(Behavior.IDLE)
        session = self.dashboard.focus_page.session
        self.focus_overlay.render(state, display, self.dashboard.saved_appearance, self.window.geometry(),
                                  session.seconds_left / session.duration)
        if changed and not active and not self.hidden and not self.paused and not self.dashboard.isVisible() and not self._interacting:
            self._resume()

    def _focus_completed(self):
        self._play_completion_alert("focus")
        if self.dashboard.isVisible() and not self.dashboard._closing:
            self.dashboard.react(Behavior.HAPPY, "Focus complete!")
        elif not self.hidden and not self.paused:
            self.window.say("Focus complete!")
            self.speech.start(self.rng.randint(14000, 32000))
        else:
            self.background_focus_completed.emit()

    def _resume(self):
        self._interacting = False
        if self.hidden or self.paused:
            return
        self.repaint.start()
        self._idle()
        if not self.focusing:
            self.speech.start(self.rng.randint(4400, 8200))

    def _idle(self):
        self.window.set_behavior(Behavior.IDLE)
        if not self.hidden and not self.paused and not self.stationary and not self.focusing and not self._interacting and not self.dashboard.isVisible() and self.desktop.areas:
            self.next_behavior.start(self.rng.randint(680, 2050))

    def _choose_behavior(self):
        if self.stationary or self.focusing:
            self._idle()
            return
        weights = (41, 0, 0, 26) if self.window.reduced_motion else (41, 18, 15, 26)
        behavior = self.rng.choices(
            (Behavior.WALK, Behavior.RUN, Behavior.JUMP, Behavior.IDLE),
            weights=weights,
        )[0]
        if behavior is Behavior.IDLE:
            self._idle()
            return
        self._move(behavior)

    def _move(self, behavior):
        self.start = self.window.pos().toTuple()
        self.jump_height = 0
        if behavior is Behavior.JUMP:
            self.end, self.jump_height = self.desktop.jump(self.start, self.window.facing, self.rng)
            duration = CLIPS[behavior].duration_ms
            easing = QEasingCurve.Type.Linear
        else:
            running = behavior is Behavior.RUN
            distance = self.rng.randint(165, 380) if running else self.rng.randint(65, 200)
            speed = self.rng.uniform(152, 230) if running else self.rng.uniform(52, 96)
            if self.character:
                speed *= self.character.speed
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

    def _speak(self):
        if self.focusing:
            return
        behavior = self.window.behavior
        if self.character and self.character.speech:
            lines = self.character.speech.get(behavior, self.character.speech[Behavior.IDLE])
        elif self.window.sprites.is_custom:
            lines = {
                Behavior.IDLE: ("Pika Pika!", "Pika Chu!"),
                Behavior.WALK: ("Pika Pika!", "Off I go!"),
                Behavior.RUN: ("Pikaaa!", "Zoom!"),
                Behavior.JUMP: ("Pika Chu!", "Wheee!"),
            }.get(behavior, ("Pika Pika!",))
        else:
            lines = {
                Behavior.IDLE: ("Hi there!", "Little break?", "You've got this!"),
                Behavior.WALK: ("Off I go!", "What’s over here?"),
                Behavior.RUN: ("Zoom!", "Here I go!"),
                Behavior.JUMP: ("Boing!", "Wheee!"),
            }.get(behavior, ("Hi there!",))
        self.window.say(self.rng.choice(lines))
        self.speech.start(self.rng.randint(14000, 32000))
