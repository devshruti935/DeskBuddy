import os
from datetime import date, timedelta
from importlib.util import find_spec
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from desktop_buddy.behaviors import CELL, CLIPS, Behavior
from desktop_buddy.task_store import TaskStore


QT_AVAILABLE = find_spec("PySide6") is not None
if QT_AVAILABLE:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QDate, QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent, QPixmap
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox, QToolButton

    from desktop_buddy.controller import PetController
    from desktop_buddy.sprites import Sprites
    from desktop_buddy.window import PetWindow


@skipUnless(QT_AVAILABLE, "PySide6 is required for Qt integration tests")
class QtTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.directory = TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.sprites = Sprites(Path(cls.directory.name))

    def test_placeholder_animates_every_behavior(self):
        for behavior, clip in CLIPS.items():
            with self.subTest(behavior=behavior):
                middle = clip.frames * 1000 // clip.fps // 3
                first_frame = self.sprites.frame(behavior, 0).toImage()
                next_frame = self.sprites.frame(behavior, middle).toImage()
                self.assertTrue(first_frame.hasAlphaChannel())
                self.assertNotEqual(first_frame, next_frame)
                if not clip.loop:
                    self.assertEqual(
                        self.sprites.frame(behavior, 3000).toImage(),
                        self.sprites.frame(behavior, 4000).toImage(),
                    )

    def test_loading_only_one_valid_strip_preserves_other_clips(self):
        with TemporaryDirectory() as folder:
            sheet = QPixmap(CELL * CLIPS[Behavior.WALK].frames, CELL)
            sheet.fill(Qt.GlobalColor.green)
            self.assertTrue(sheet.save(str(Path(folder) / "walk.png")))
            sprites = Sprites(Path(folder))
            self.assertFalse(sprites.is_custom)
            self.assertEqual(sprites.frame(Behavior.WALK, 0).width(), CELL)
            self.assertEqual(sprites.frame(Behavior.IDLE, 0).width(), CELL * 2)

    def test_motion_bubble_and_idle_transition(self):
        window, controller = self._open_pet()
        controller.next_behavior.stop()
        controller._move(Behavior.JUMP)
        controller.motion.setCurrentTime(controller.motion.duration() // 2)
        self.assertEqual(window.behavior, Behavior.JUMP)
        self.assertLess(window.y(), controller.start[1])
        controller.motion.setCurrentTime(controller.motion.duration())
        self.assertEqual(window.pos().toTuple(), controller.end)
        self.assertEqual(window.behavior, Behavior.IDLE)
        self.assertTrue(controller.next_behavior.isActive())
        controller.speech.start(1)
        QTest.qWait(30)
        self.assertTrue(window.message)
        self.assertGreaterEqual(controller.speech.interval(), 14000)
        window.bubble.setCurrentTime(window.bubble.duration())
        self.assertEqual(window.message, "")

    def test_click_opens_dashboard_and_esc_resumes_roaming(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        controller.next_behavior.stop()
        controller._move(Behavior.JUMP)
        window.say("Boing!")
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        self.assertFalse(window.isVisible())
        self.assertTrue(dashboard.isVisible())
        self.assertFalse(controller.next_behavior.isActive())
        self.assertFalse(controller.speech.isActive())
        self.assertFalse(window.message)
        small_size = dashboard.size()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertGreater(dashboard.width(), small_size.width())
        self.assertEqual(dashboard.date.text(), QDate.currentDate().toString("d MMMM yyyy"))
        screen = self.app.screenAt(window.geometry().center()) or self.app.primaryScreen()
        self.assertTrue(screen.availableGeometry().contains(dashboard.geometry()))

        QTest.keyClick(dashboard, Qt.Key.Key_Escape)
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertFalse(dashboard.isVisible())
        self.assertTrue(window.isVisible())
        self.assertTrue(controller.next_behavior.isActive())
        self.assertTrue(controller.speech.isActive())

    def test_dismiss_during_expansion_can_reopen_with_close_button(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        QTest.keyClick(dashboard, Qt.Key.Key_Escape)
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(window.isVisible())

        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        QTest.mouseClick(dashboard.close_button, Qt.MouseButton.LeftButton)
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(window.isVisible())
        self.assertFalse(dashboard.isVisible())
        self.assertFalse(dashboard.refresh.isActive())

    def test_drag_moves_the_pet_within_bounds_without_opening_dashboard(self):
        window, controller = self._open_pet()
        start = window.pos()
        local = window.rect().center()
        pickup = window.mapToGlobal(local)
        QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=local)
        self.assertFalse(controller.next_behavior.isActive())
        destination = pickup - QPoint(4000, 4000)
        move = QMouseEvent(
            QEvent.Type.MouseMove, QPointF(window.mapFromGlobal(destination)), QPointF(destination),
            Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(window, move)
        expected = controller.desktop.closest((start.x() - 4000, start.y() - 4000)).fit(
            (start.x() - 4000, start.y() - 4000)
        )
        self.assertEqual(window.pos().toTuple(), expected)
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease, QPointF(window.mapFromGlobal(destination)),
            QPointF(destination), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(window, release)
        self.assertTrue(window.isVisible())
        self.assertFalse(controller.dashboard.isVisible())
        self.assertTrue(controller.next_behavior.isActive())

    def test_dashboard_task_workflow_persists_across_instances(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.sqlite3"
            window, controller = self._open_pet(path)
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
            dashboard = controller.dashboard
            dashboard.transition.setCurrentTime(dashboard.transition.duration())
            panel = dashboard.tasks
            panel.title.setText("Confirm kraft paper dispatch")
            QTest.keyClick(panel.title, Qt.Key.Key_Return)
            panel.title.setText("Review purchase order")
            QTest.mouseClick(panel.save_button, Qt.MouseButton.LeftButton)
            self.assertEqual(panel.progress_text.text(), "0 of 2 done today")

            row = self._task_row(panel, panel.tasks[0].id)
            row.findChild(QToolButton).menu().actions()[0].trigger()
            self.assertEqual(panel.save_button.text(), "Save")
            panel.title.setText("Confirm revised dispatch")
            QTest.keyClick(panel.title, Qt.Key.Key_Return)
            row = self._task_row(panel, panel.tasks[0].id)
            row.findChild(QCheckBox).click()
            self.assertEqual(panel.progress_text.text(), "1 of 2 done today")
            self.assertEqual(panel.tasks[1].title, "Confirm revised dispatch")
            QTest.keyClick(dashboard, Qt.Key.Key_Escape)
            dashboard.transition.setCurrentTime(dashboard.transition.duration())
            window.hide()

            fresh_pet, fresh_controller = self._open_pet(path)
            QTest.mouseClick(fresh_pet, Qt.MouseButton.LeftButton, pos=fresh_pet.rect().center())
            fresh_dashboard = fresh_controller.dashboard
            fresh_dashboard.transition.setCurrentTime(fresh_dashboard.transition.duration())
            panel = fresh_dashboard.tasks
            self.assertEqual(panel.progress_text.text(), "1 of 2 done today")
            completed = panel.tasks[1]
            self.assertEqual(completed.completed_on, date.today())
            row = self._task_row(panel, completed.id)
            row.findChild(QCheckBox).click()
            self.assertEqual(panel.progress_text.text(), "0 of 2 done today")
            menu = self._task_row(panel, completed.id).findChild(QToolButton).menu()
            with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.No):
                menu.actions()[1].trigger()
            self.assertEqual(len(panel.tasks), 2)
            with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
                menu.actions()[1].trigger()
            self.assertEqual([task.title for task in TaskStore(path).list_tasks()], ["Review purchase order"])
            self.assertEqual(panel.progress_text.text(), "0 of 1 done today")

    def test_daily_progress_keeps_older_completions_out_of_today(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.sqlite3"
            store = TaskStore(path)
            today = date.today()
            yesterday = today - timedelta(days=1)
            store.set_completed(store.add("Yesterday"), yesterday)
            store.set_completed(store.add("Today"), today)
            store.add("Pending")
            window, controller = self._open_pet(path)
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
            panel = controller.dashboard.tasks
            self.assertEqual(len(panel.tasks), 3)
            self.assertEqual(panel.progress_text.text(), "1 of 2 done today")
            panel.update_progress(today + timedelta(days=1))
            self.assertEqual(panel.progress_text.text(), "0 of 1 done today")

    def _task_row(self, panel, task_id):
        for index in range(panel.list_layout.count()):
            widget = panel.list_layout.itemAt(index).widget()
            if widget and widget.property("taskId") == task_id:
                return widget
        self.fail(f"No task row with ID {task_id}")

    def _open_pet(self, path=None):
        if path is None:
            directory = TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            path = Path(directory.name) / "tasks.sqlite3"
        window = PetWindow(self.sprites)
        self.addCleanup(window.deleteLater)
        controller = PetController(window, Random(3), TaskStore(path))
        self.addCleanup(controller.dashboard.hide)
        self.addCleanup(controller.dashboard.refresh.stop)
        self.addCleanup(controller.dashboard.date_refresh.stop)
        self.addCleanup(controller.dashboard.transition.stop)
        self.addCleanup(controller.repaint.stop)
        self.addCleanup(controller.speech.stop)
        self.addCleanup(controller.next_behavior.stop)
        controller.begin(self.app.primaryScreen())
        window.show()
        self.addCleanup(window.close)
        return window, controller
