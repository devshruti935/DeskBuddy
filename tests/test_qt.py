import os
from datetime import date, datetime, timedelta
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
    from PySide6.QtCore import QDate, QDateTime, QEvent, QPoint, QPointF, QSize, QTime, Qt
    from PySide6.QtGui import QMouseEvent, QPixmap
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox, QPushButton, QRadioButton, QToolButton

    from desktop_buddy.character_picker import CharacterPicker
    from desktop_buddy.characters import DEFAULT_CHARACTER_ID, discover_characters
    from desktop_buddy.controller import PetController
    from desktop_buddy.sprites import CHARACTER_CLIPS, Sprites
    from desktop_buddy.themes import PRESETS, Appearance, contrast, palette
    from desktop_buddy.window import PetWindow


@skipUnless(QT_AVAILABLE, "PySide6 is required for Qt integration tests")
class QtTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.directory = TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.sprites = Sprites(Path(cls.directory.name))

    def setUp(self):
        sound = patch("desktop_buddy.controller.play_alert")
        self.alert_mock = sound.start()
        self.addCleanup(sound.stop)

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
        controller.speech.timeout.emit()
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
        QTest.qWait(QApplication.doubleClickInterval() + 80)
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
        QTest.qWait(QApplication.doubleClickInterval() + 80)
        QTest.keyClick(dashboard, Qt.Key.Key_Escape)
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(window.isVisible())

        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())

        QTest.qWait(QApplication.doubleClickInterval() + 80)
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

    def test_petting_hearts_for_every_character(self):
        characters = discover_characters(Path(__file__).resolve().parents[1] / "assets" / "characters")
        for character in characters.values():
            with self.subTest(character=character.id):
                window = PetWindow(character.load_sprites())
                self.addCleanup(window.deleteLater)
                window.reduced_motion = True
                self.assertTrue(window.hasMouseTracking())
                self.assertFalse(window._is_pet_pixel(QPointF(1, 1)))

                def move(point, buttons=Qt.MouseButton.NoButton):
                    self.app.sendEvent(window, QMouseEvent(
                        QEvent.Type.MouseMove, QPointF(point), QPointF(window.mapToGlobal(point)),
                        Qt.MouseButton.NoButton, buttons, Qt.KeyboardModifier.NoModifier,
                    ))

                for facing in (1, -1):
                    window.facing = facing
                    window._clear_pet_hearts()
                    first, second = next(
                        (QPoint(x, y), QPoint(x + 10, y))
                        for y in range(40, window.height() - 10, 5)
                        for x in range(12, window.width() - 22, 5)
                        if window._is_pet_pixel(QPointF(x, y))
                        and window._is_pet_pixel(QPointF(x + 10, y))
                    )
                    with patch.object(window, "_now_ms", return_value=1000 if facing == 1 else 3000):
                        move(QPoint(1, 1))
                        move(first)
                        move(first)
                        self.assertFalse(window._hearts)
                        move(second, Qt.MouseButton.LeftButton)
                        self.assertFalse(window._hearts)
                        move(first)
                        move(second)
                        self.assertEqual(len(window._hearts), 2)
                        self.assertTrue(window._heart_timer.isActive())
                        self.assertFalse(window.grab().isNull())
                    with patch.object(window, "_now_ms", return_value=2500 if facing == 1 else 4500):
                        window._advance_hearts()
                        self.assertFalse(window._hearts)
                        self.assertFalse(window._heart_timer.isActive())
                window.close()

    def test_dashboard_task_workflow_persists_across_instances(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.sqlite3"
            window, controller = self._open_pet(path)
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
            QTest.qWait(QApplication.doubleClickInterval() + 80)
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
            QTest.qWait(QApplication.doubleClickInterval() + 80)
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
            windows = set(self.app.topLevelWidgets())
            with patch.object(QMessageBox, "exec", side_effect=AssertionError("Unexpected separate popup")):
                next(action for action in menu.actions() if action.text() == "Delete").trigger()
            self.assertIs(panel.views.currentWidget(), panel.delete_page)
            self.assertIs(panel.delete_page.window(), fresh_dashboard)
            self.assertEqual(set(self.app.topLevelWidgets()), windows)
            self.assertEqual(panel.delete_title.text(), completed.title)
            self.assertEqual(len(TaskStore(path).list_tasks()), 2)
            panel.delete_cancel.click()
            self.assertIs(panel.views.currentWidget(), panel.list_page)
            self.assertEqual(len(panel.tasks), 2)
            next(action for action in menu.actions() if action.text() == "Delete").trigger()
            QTest.keyClick(fresh_dashboard, Qt.Key.Key_Escape)
            self.assertIs(panel.views.currentWidget(), panel.list_page)
            self.assertTrue(fresh_dashboard.isVisible())
            self.assertEqual(len(TaskStore(path).list_tasks()), 2)
            next(action for action in menu.actions() if action.text() == "Delete").trigger()
            with patch("desktop_buddy.dashboard.startup.startup_enabled", return_value=False):
                fresh_dashboard.settings_button.click()
                self.assertIsNone(panel.pending_delete)
                fresh_dashboard.settings_button.click()
            next(action for action in menu.actions() if action.text() == "Delete").trigger()
            panel.delete_confirm.click()
            self.assertIs(panel.views.currentWidget(), panel.list_page)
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
            QTest.qWait(QApplication.doubleClickInterval() + 80)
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

    def test_reaction_changes_on_the_final_completion_and_returns_to_idle(self):
        window, controller = self._open_pet()
        for title in ("Confirm dispatch", "Check stock"):
            controller.task_store.add(title)
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        QTest.qWait(QApplication.doubleClickInterval() + 80)
        dashboard = controller.dashboard
        panel = dashboard.tasks
        self.assertEqual(dashboard.portrait.behavior, Behavior.SURPRISED)
        self.assertEqual(panel.level_text.text(), "Level 1 · 0 XP")
        self._task_row(panel, panel.tasks[0].id).findChild(QCheckBox).click()
        self.assertEqual(dashboard.portrait.behavior, Behavior.HAPPY)
        self.assertEqual(dashboard.reaction_text.text(), "Nice work!")
        self.assertEqual(panel.xp_bar.value(), 10)
        self.assertEqual(panel.streak_text.text(), "1-day streak")
        self.assertFalse(hasattr(panel, "rewards_button"))
        self._task_row(panel, panel.tasks[0].id).findChild(QCheckBox).click()
        self.assertEqual(dashboard.portrait.behavior, Behavior.CELEBRATE)
        self.assertEqual(dashboard.reaction_text.text(), "All tasks done!")
        dashboard.reaction_timer.stop()
        dashboard.reaction_timer.timeout.emit()
        self.assertEqual(dashboard.portrait.behavior, Behavior.IDLE)

    def test_each_character_pack_has_its_own_animation_frames(self):
        characters = discover_characters(Path(__file__).resolve().parents[1] / "assets" / "characters")
        self.assertEqual(set(characters), {"miso", "bao", "puff", "pebble", "nori"})
        initials = {behavior: [] for behavior in CHARACTER_CLIPS}
        for character in characters.values():
            self.assertFalse(character.preview().isNull())
            sprites = character.load_sprites()
            for behavior in CHARACTER_CLIPS:
                with self.subTest(character=character.id, behavior=behavior.value):
                    initial = sprites.frame(behavior, 0).toImage()
                    animated = sprites.frame(behavior, CLIPS[behavior].duration_ms // 3).toImage()
                    self.assertTrue(initial.hasAlphaChannel())
                    frame_size = CELL if character.id == "miso" else CELL * 2
                    self.assertEqual(initial.size().toTuple(), (frame_size, frame_size))
                    self.assertNotEqual(initial, animated)
                    self.assertNotIn(initial, initials[behavior])
                    initials[behavior].append(initial)

    def test_theme_preview_reverts_and_applied_appearance_survives_reopening(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        store = controller.task_store
        controller._open_dashboard()
        initial_style = dashboard.styleSheet()
        with patch("desktop_buddy.dashboard.startup.startup_enabled", return_value=False):
            dashboard.settings_button.click()
            dashboard.customization_button.click()
            self.assertIs(dashboard.pages.currentWidget(), dashboard.customization_page)
            dashboard.dashboard_theme_button.click()
            dashboard.theme_choice.setCurrentText("Midnight Dark")
            self.assertTrue(dashboard.appearance.dark)
            self.assertNotEqual(dashboard.styleSheet(), initial_style)
            self.assertEqual(store.appearance(), {})
            dashboard.reject()
            self.assertEqual(dashboard.styleSheet(), initial_style)
            self.assertIs(dashboard.pages.currentWidget(), dashboard.customization_page)
            dashboard.dashboard_theme_button.click()
            dashboard.theme_choice.setCurrentText("Sage Green")
            dashboard.mode_choice.setCurrentIndex(1)
            dashboard.accent_input.setText("#zzzzzz")
            self.assertFalse(dashboard.appearance_apply.isEnabled())
            dashboard.accent_input.setText("#579166")
            dashboard.clock_choice.setChecked(True)
            dashboard.full_date_choice.setChecked(False)
            self.assertFalse(hasattr(dashboard, "motion_choice"))
            dashboard.appearance_apply.click()
        self.assertFalse(window.reduced_motion)
        self.assertIs(dashboard.pages.currentWidget(), dashboard.customization_page)
        _, reopened = self._open_pet(store.path)
        self.assertEqual(reopened.dashboard.saved_appearance, Appearance("Sage Green", True, "#579166", False, True, False))
        self.assertFalse(reopened.window.reduced_motion)

    def test_header_clock_and_progress_roll_over_to_the_new_day(self):
        _, controller = self._open_pet()
        dashboard = controller.dashboard
        store = controller.task_store
        today = date.today()
        store.set_completed(store.add("Finished"), today)
        store.add("Pending")
        dashboard.tasks.reload()
        self.assertEqual(dashboard.header_stats.text(), "1 completed today · 50%")
        tomorrow = QDate.currentDate().addDays(1)
        with patch("desktop_buddy.dashboard.QDateTime") as clock:
            clock.currentDateTime.return_value = QDateTime(tomorrow, QTime(0, 4))
            dashboard._update_date()
        self.assertEqual(dashboard.date.text(), tomorrow.toString("d MMMM yyyy"))
        self.assertEqual(dashboard.day.text(), tomorrow.toString("dddd"))
        self.assertEqual(dashboard.clock_label.text(), "00:04")
        self.assertEqual(dashboard.header_stats.text(), "0 completed today · 0%")

    def test_all_presets_keep_readable_text_with_custom_accents(self):
        for theme in PRESETS:
            for dark in (False, True):
                for accent in ("", "#ffffff", "#000000", "#a578ee"):
                    with self.subTest(theme=theme, dark=dark, accent=accent):
                        colors = palette(Appearance(theme, dark, accent))
                        self.assertGreaterEqual(contrast(colors["accent"], colors["on_accent"]), 4.5)
                        for surface in ("bg", "card", "raised", "hover"):
                            self.assertGreaterEqual(contrast(colors[surface], colors["muted"]), 4.5)
                            self.assertGreaterEqual(contrast(colors[surface], colors["text"]), 4.5)

    def test_confirmed_character_switch_saves_only_selection_and_respects_stationary_mode(self):
        characters = discover_characters(Path(__file__).resolve().parents[1] / "assets" / "characters")
        window, controller = self._open_pet(characters=characters, character=characters[DEFAULT_CHARACTER_ID])
        store = controller.task_store
        task_id = store.add("Review paperwork")
        store.set_completed(task_id, date.today())
        store._set_setting("theme", "custom theme")
        tasks, progress = store.list_tasks(), store.progress(date.today())
        dashboard = controller.dashboard
        controller._open_dashboard()
        windows = set(self.app.topLevelWidgets())
        with patch("desktop_buddy.dashboard.startup.startup_enabled", return_value=False, create=True):
            dashboard.settings_button.click()
            self.assertIs(dashboard.pages.currentWidget(), dashboard.settings_page)
            self.assertIs(dashboard.settings_page.window(), dashboard)
            self.assertEqual(dashboard.customization_button.text(), "Customization")
            dashboard.customization_button.click()
            self.assertIs(dashboard.pages.currentWidget(), dashboard.customization_page)
            self.assertEqual(dashboard.buddy_selection_button.text(), "Buddy Selection")
            self.assertEqual(dashboard.dashboard_theme_button.text(), "Dashboard Theme")
            dashboard.buddy_selection_button.click()
        picker = dashboard.pages.currentWidget()
        self.assertIsInstance(picker, CharacterPicker)
        self.assertIs(picker.window(), dashboard)
        self.assertEqual(set(self.app.topLevelWidgets()), windows)
        self.assertTrue(picker.findChild(QRadioButton, "character-miso").isChecked())
        picker.findChild(QRadioButton, "character-nori").click()
        self.assertIsNone(store.selected_character())
        with patch("desktop_buddy.dashboard.startup.startup_enabled", return_value=False):
            picker.confirm.click()
        self.assertIs(dashboard.pages.currentWidget(), dashboard.customization_page)
        with patch("desktop_buddy.dashboard.startup.startup_enabled", return_value=False):
            QTest.keyClick(dashboard, Qt.Key.Key_Escape)
        self.assertIs(dashboard.pages.currentWidget(), dashboard.settings_page)
        QTest.keyClick(dashboard, Qt.Key.Key_Escape)
        self.assertIs(dashboard.pages.currentWidget(), dashboard.tasks)
        self.assertEqual(TaskStore(store.path).selected_character(), "nori")
        self.assertEqual(dashboard.brand.text(), "Nori's desk")
        self.assertIs(window.sprites, dashboard.portrait.sprites)
        self.assertEqual(store.list_tasks(), tasks)
        self.assertEqual(store.progress(date.today()), progress)
        self.assertEqual(store._get_setting("theme"), "custom theme")

        controller._set_stationary(True)
        self.assertTrue(TaskStore(store.path).stationary())
        start = window.pos()
        for _ in range(12):
            controller._choose_behavior()
            self.assertIs(window.behavior, Behavior.IDLE)
            self.assertEqual(window.pos(), start)
        window.set_behavior(Behavior.IDLE)
        controller._speak()
        self.assertIn(window.message, characters["nori"].speech[Behavior.IDLE])

    def test_idle_bubbles_stay_available(self):
        window, controller = self._open_pet()
        with patch.object(controller.rng, "choices", return_value=[Behavior.IDLE]) as choose:
            controller._choose_behavior()
        self.assertEqual(set(choose.call_args.args[0]), {Behavior.IDLE, Behavior.WALK, Behavior.RUN, Behavior.JUMP})
        self.assertEqual(window.behavior, Behavior.IDLE)
        controller._speak()
        self.assertIn(window.message, ("Hi there!", "Little break?", "You've got this!"))
        controller._choose_behavior()
        self.assertEqual(window.behavior, Behavior.IDLE)

    def test_focus_session_continues_while_dashboard_closed_and_reports_completion(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        panel = dashboard.focus_page
        self.addCleanup(panel.timer.stop)
        now = [100.0]
        panel.session._clock = lambda: now[0]
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        dashboard.focus_button.click()
        self.assertIs(dashboard.pages.currentWidget(), panel)
        self.assertEqual(panel.countdown.text(), "25:00")
        panel.duration.setValue(1)
        panel.start_button.click()
        self.assertTrue(panel.timer.isActive())
        now[0] += 15
        panel._tick()
        self.assertEqual(panel.countdown.text(), "00:45")
        panel.start_button.click()
        self.assertEqual(panel.session.state, "paused")
        now[0] += 10
        panel.start_button.click()
        dashboard.settings_button.click()
        self.assertIs(dashboard.pages.currentWidget(), dashboard.tasks)
        self.assertEqual(dashboard.focus_button.text(), "Focus 00:45")
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(panel.timer.isActive())
        now[0] += 45
        panel._tick()
        self.assertEqual(window.message, "Focus complete!")
        self.alert_mock.assert_called_once_with("focus")
        self.assertFalse(panel.timer.isActive())
        self.assertEqual(dashboard.focus_button.text(), "Focus done")
        controller._open_dashboard()
        dashboard.focus_button.click()
        self.assertEqual(panel.countdown.text(), "00:00")
        self.assertEqual(panel.status.text(), "Focus session complete!")
        panel.reset_button.click()
        self.assertEqual(panel.countdown.text(), "01:00")

    def test_optional_task_reminder_alerts_while_dashboard_closed(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        task_id = controller.task_store.add("Prepare order")
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        panel = dashboard.tasks
        panel.reload()
        action = next(a for a in self._task_row(panel, task_id).findChild(QToolButton).menu().actions()
                      if a.text() == "Set reminder")
        action.trigger()
        self.assertIs(panel.views.currentWidget(), panel.reminder_page)
        due = (datetime.now() + timedelta(minutes=10)).replace(second=0, microsecond=0)
        panel.reminder_presets[15].click()
        quick_due = panel._reminder_datetime()
        self.assertGreater(quick_due, datetime.now() + timedelta(minutes=14))
        due = due.replace(hour=13, minute=5) if due.replace(hour=13, minute=5) > datetime.now() else due + timedelta(days=1)
        panel._set_reminder_datetime(due)
        self.assertEqual(panel._reminder_datetime(), due)
        panel.reminder_save.click()
        self.assertEqual(controller.task_store.list_tasks()[0].reminder_at, due)
        self.assertIs(panel.views.currentWidget(), panel.list_page)
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(controller.reminder_timer.isActive())
        controller._check_reminders(due)
        self.assertTrue(controller.reminder_notice.isVisible())
        self.assertEqual(controller.reminder_notice.items.item(0).text(), "Prepare order")
        controller._check_reminders(due + timedelta(minutes=1))
        self.assertEqual(controller.reminder_notice.items.count(), 1)
        self.alert_mock.assert_called_once_with("reminder")
        controller.reminder_notice.reject()
        self.assertFalse(controller.reminder_notice.isVisible())
        self.assertEqual(controller.reminder_notice.items.count(), 0)

    def test_notification_chime_setting_is_optional_and_persists(self):
        window, controller = self._open_pet()
        self.assertTrue(controller.dashboard.alert_sound_enabled)
        controller._play_completion_alert("focus")
        self.alert_mock.assert_called_once()
        controller.dashboard.settings_alert_sound.setChecked(False)
        self.assertFalse(TaskStore(controller.task_store.path).notification_sound())
        controller._play_completion_alert("focus")
        self.alert_mock.assert_called_once()
        controller.dashboard.settings_alert_sound.setChecked(True)
        controller._play_completion_alert("focus")
        self.assertEqual(self.alert_mock.call_count, 2)

    def test_dashboard_has_no_voice_controls(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        self.assertFalse(hasattr(controller, "voice"))
        self.assertIsNone(dashboard.findChild(QPushButton, "voiceToggle"))
        self.assertIsNone(dashboard.findChild(QCheckBox, "settingsVoice"))
        window.say("Miso!")
        self.assertEqual(window.message, "Miso!")

    def test_hide_show_and_pause_leave_productivity_running(self):
        window, controller = self._open_pet()
        controller.dashboard.focus_page._toggle()
        controller.hide_buddy()
        self.assertTrue(controller.hidden)
        self.assertFalse(window.isVisible())
        self.assertFalse(controller.repaint.isActive())
        self.assertTrue(controller.reminder_timer.isActive())
        self.assertTrue(controller.dashboard.focus_page.timer.isActive())
        controller.show_buddy()
        self.assertTrue(window.isVisible())
        self.assertTrue(controller.repaint.isActive())
        controller.set_paused(True)
        self.assertFalse(controller.repaint.isActive())
        self.assertFalse(controller.next_behavior.isActive())
        self.assertTrue(controller.dashboard.focus_page.timer.isActive())
        controller.set_paused(False)
        self.assertTrue(controller.repaint.isActive())
        controller.dashboard.focus_page._reset()

    def test_tray_open_dashboard_holds_buddy_and_hide_stays_hidden(self):
        window, controller = self._open_pet()
        controller._open_dashboard()
        self.assertTrue(controller.dashboard.isVisible())
        self.assertFalse(controller.speech.isActive())
        controller.hide_buddy()
        dashboard = controller.dashboard
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertFalse(window.isVisible())
        self.assertFalse(dashboard.isVisible())
        controller.show_buddy()
        self.assertTrue(window.isVisible())

    def test_lockfile_prevents_duplicate_instance(self):
        from PySide6.QtCore import QLockFile
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "instance.lock")
            primary, secondary = QLockFile(path), QLockFile(path)
            primary.setStaleLockTime(0)
            secondary.setStaleLockTime(0)
            self.assertTrue(primary.tryLock(0))
            self.assertFalse(secondary.tryLock(0))
            primary.unlock()
            self.assertTrue(secondary.tryLock(0))
            secondary.unlock()

    def test_updater_tray_manual_check_and_auto_preference(self):
        from desktop_buddy.tray import BuddyTray
        from desktop_buddy.updater import UpdateManager
        from PySide6.QtGui import QIcon
        window, controller = self._open_pet()
        tray = BuddyTray(controller, QIcon())
        manager = UpdateManager(controller, tray)
        manager.enabled = True
        manager.check_action.setEnabled(True)
        self.addCleanup(manager.schedule.stop)
        self.addCleanup(manager.poll.stop)
        self.addCleanup(tray.hide)
        with patch.object(manager, "_start") as start:
            manager.check_action.trigger()
            self.assertTrue(manager.manual)
            start.assert_called_once()
        manager._toggle_auto(False)
        self.assertFalse(controller.task_store.automatic_updates())
        manager._toggle_auto(True)
        self.assertTrue(controller.task_store.automatic_updates())

    def test_notes_autosave_and_switch_without_losing_edits(self):
        _, controller = self._open_pet()
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        dashboard.notes_button.click()
        notes = dashboard.notes_page
        self.assertIs(dashboard.pages.currentWidget(), notes)
        notes.add_button.click()
        first = notes.note_id
        notes.title.setText("Supplier notes")
        notes.editor.setPlainText("Call on Monday\nConfirm rate")
        notes.back_button.click()
        notes.add_button.click()
        second = notes.note_id
        self.assertNotEqual(first, second)
        notes.title.setText("Tomorrow")
        notes.editor.setPlainText("Check stock")
        notes.back_button.click()
        self.assertEqual(len(notes.cards), 2)
        notes.cards[first].click()
        self.assertTrue(notes.editor.isReadOnly())
        notes.edit_button.click()
        self.assertEqual(notes.editor.toPlainText(), "Call on Monday\nConfirm rate")
        notes.editor.setPlainText("Revised notes")
        dashboard.settings_button.click()
        reopened = TaskStore(controller.task_store.path)
        records = {note.id: note for note in reopened.list_notes()}
        self.assertEqual(records[first].body, "Revised notes")
        self.assertEqual(records[second].body, "Check stock")
        dashboard.notes_button.click()
        notes.cards[first].click()
        windows = set(self.app.topLevelWidgets())
        notes.delete_button.click()
        self.assertIs(notes.views.currentWidget(), notes.delete_page)
        self.assertIs(notes.delete_page.window(), dashboard)
        self.assertEqual(set(self.app.topLevelWidgets()), windows)
        self.assertEqual(len(reopened.list_notes()), 2)
        notes.delete_cancel.click()
        self.assertIs(notes.views.currentWidget(), notes.detail)
        notes.delete_button.click()
        notes.delete_confirm.click()
        self.assertEqual(len(reopened.list_notes()), 1)

    def test_pet_name_rename_persists_and_blank_resets(self):
        characters = discover_characters(Path(__file__).resolve().parents[1] / "assets" / "characters")
        _, controller = self._open_pet(characters=characters, character=characters[DEFAULT_CHARACTER_ID])
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        dashboard._show_collection()
        picker = dashboard.collection_page
        windows = set(self.app.topLevelWidgets())
        picker.pencils[DEFAULT_CHARACTER_ID].click()
        self.assertIs(picker.views.currentWidget(), picker.rename_page)
        self.assertIs(picker.rename_page.window(), dashboard)
        self.assertEqual(set(self.app.topLevelWidgets()), windows)
        picker.rename_input.setText("Chiku")
        picker.rename_save.click()
        self.assertEqual(dashboard.brand.text(), "Chiku's desk")
        self.assertEqual(picker.radios[DEFAULT_CHARACTER_ID].text(), "Chiku")
        self.assertEqual(TaskStore(controller.task_store.path).pet_name(dashboard.character_id), "Chiku")
        picker.pencils["nori"].click()
        picker.rename_input.setText("Luna")
        picker.rename_save.click()
        self.assertEqual(picker.radios["nori"].text(), "Luna")
        self.assertEqual(dashboard.brand.text(), "Chiku's desk")
        self.assertIsNone(controller.task_store.selected_character())
        picker.pencils[DEFAULT_CHARACTER_ID].click()
        picker.rename_input.setText("Not saved")
        picker.rename_cancel.click()
        self.assertEqual(controller.task_store.pet_name(DEFAULT_CHARACTER_ID), "Chiku")
        picker.pencils[DEFAULT_CHARACTER_ID].click()
        picker.rename_input.clear()
        picker.rename_save.click()
        self.assertIsNone(TaskStore(controller.task_store.path).pet_name(dashboard.character_id))
        self.assertNotEqual(dashboard.brand.text(), "Chiku's desk")

    def test_focus_overlay_stays_visible_and_buddy_does_not_roam(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        dashboard.focus_button.click()
        panel = dashboard.focus_page
        now = [0.0]
        panel.session._clock = lambda: now[0]
        panel.duration.setValue(1)
        panel.start_button.click()
        self.assertTrue(controller.focus_overlay.isVisible())
        self.assertEqual(controller.focus_overlay.time.text(), "01:00")
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertTrue(window.isVisible())
        self.assertFalse(controller.next_behavior.isActive())
        self.assertFalse(controller.speech.isActive())
        before = window.pos()
        controller._choose_behavior()
        self.assertEqual(window.pos(), before)
        now[0] = 17
        panel._tick()
        self.assertEqual(controller.focus_overlay.time.text(), "00:43")
        self.assertAlmostEqual(controller.focus_overlay.ring.fraction, 43 / 60)
        panel._toggle()
        self.assertEqual(controller.focus_overlay.status.text(), "Paused")
        self.assertTrue(controller.focus_overlay.ring.paused)
        self.assertFalse(controller.next_behavior.isActive())
        panel._toggle()
        now[0] = 60
        panel._tick()
        self.assertFalse(controller.focus_overlay.isVisible())
        self.assertTrue(controller.next_behavior.isActive())
        self.assertFalse(controller.stationary)

    def test_dashboard_title_drag_and_remembered_position(self):
        _, controller = self._open_pet()
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        old = dashboard.pos()
        title = dashboard.brand
        local = title.rect().center()
        start = title.mapToGlobal(local)
        dest = start - QPoint(80, 60)
        press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(local), QPointF(start), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        move = QMouseEvent(QEvent.Type.MouseMove, QPointF(local - QPoint(80, 60)), QPointF(dest), Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        release = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(local), QPointF(dest), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(title, press)
        self.app.sendEvent(title, move)
        self.app.sendEvent(title, release)
        dragged = dashboard.pos()
        self.assertNotEqual(dragged, old)
        self.assertTrue(self.app.primaryScreen().availableGeometry().contains(dashboard.geometry()))
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertLessEqual((dashboard.pos() - dragged).manhattanLength(), 3)

    def test_dashboard_corner_resize_retains_default_and_session_size(self):
        _, controller = self._open_pet()
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        bounds = self.app.primaryScreen().availableGeometry()
        default = QSize(min(406, bounds.width()), min(538, bounds.height()))
        self.assertEqual(dashboard.size(), default)
        grip = dashboard.resize_handle
        self.assertTrue(grip.isVisible())
        self.assertEqual(grip.cursor().shape(), Qt.CursorShape.SizeFDiagCursor)

        def resize(delta):
            local = grip.rect().center()
            start = grip.mapToGlobal(local)
            dest = start + delta
            self.app.sendEvent(grip, QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(local), QPointF(start), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
            self.app.sendEvent(grip, QMouseEvent(QEvent.Type.MouseMove, QPointF(local + delta), QPointF(dest), Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
            self.app.sendEvent(grip, QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(local), QPointF(dest), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
            self.app.processEvents()

        resize(QPoint(100, 90))
        enlarged = QSize(min(506, bounds.width()), min(628, bounds.height()))
        self.assertEqual(dashboard.size(), enlarged)
        self.assertEqual(dashboard.panel.size(), enlarged)
        self.assertTrue(bounds.contains(dashboard.geometry()))
        self.assertEqual(dashboard.focus_button.size(), dashboard.notes_button.size())
        self.assertEqual(grip.pos(), QPoint(enlarged.width() - 23, enlarged.height() - 23))
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.assertEqual(dashboard.size(), enlarged)
        resize(QPoint(-1000, -1000))
        self.assertEqual(dashboard.size(), default)
        self.assertEqual(dashboard.panel.size(), default)
        resize(QPoint(5000, 5000))
        self.assertTrue(bounds.contains(dashboard.geometry()))
        self.assertEqual(dashboard.size(), bounds.size())
        _, fresh = self._open_pet()
        fresh._open_dashboard()
        fresh.dashboard.transition.setCurrentTime(fresh.dashboard.transition.duration())
        self.assertEqual(fresh.dashboard.size(), default)

    def test_double_click_toggles_pin_without_opening_dashboard(self):
        window, controller = self._open_pet()
        self.assertIsNone(controller.dashboard.findChild(QCheckBox, "settingsStationary"))
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        self.assertTrue(window._single_click.isActive())
        QTest.mouseDClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        QTest.qWait(QApplication.doubleClickInterval() + 80)
        self.assertFalse(controller.dashboard.isVisible())
        self.assertTrue(controller.stationary)
        self.assertFalse(controller.next_behavior.isActive())
        self.assertTrue(TaskStore(controller.task_store.path).stationary())
        QTest.mouseDClick(window, Qt.MouseButton.LeftButton, pos=window.rect().center())
        self.assertFalse(controller.stationary)
        self.assertTrue(controller.next_behavior.isActive())
        self.assertFalse(TaskStore(controller.task_store.path).stationary())

    def test_equal_navigation_button_sizes_and_timer_follows_buddy(self):
        window, controller = self._open_pet()
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        self.app.processEvents()
        self.assertEqual(dashboard.focus_button.size(), dashboard.notes_button.size())
        dashboard.focus_button.click()
        dashboard.focus_page._toggle()
        dashboard.dismiss()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        screen = self.app.primaryScreen().availableGeometry()
        controller._drag_to(screen.topLeft() + QPoint(240, 180))
        timer = controller.focus_overlay.geometry()
        from desktop_buddy.behaviors import BUBBLE_SPACE
        self.assertLess(timer.bottom(), window.geometry().top() + BUBBLE_SPACE)
        self.assertLessEqual(abs(timer.center().x() - window.geometry().center().x()), 1)
        old = timer.topLeft()
        controller._drag_to(window.pos() + QPoint(40, 30))
        self.assertNotEqual(controller.focus_overlay.pos(), old)
        dashboard.focus_page._reset()

    def test_note_cards_scroll_with_no_overlaps(self):
        _, controller = self._open_pet()
        for i in range(7):
            controller.task_store.add_note(f"Note {i}", "Preview of my note")
        dashboard = controller.dashboard
        controller._open_dashboard()
        dashboard.transition.setCurrentTime(dashboard.transition.duration())
        dashboard.notes_button.click()
        self.app.processEvents()
        notes = dashboard.notes_page
        cards = list(notes.cards.values())
        self.assertEqual(len(cards), 7)
        self.assertGreater(notes.scroll.verticalScrollBar().maximum(), 0)
        for i, card in enumerate(cards):
            for other in cards[i + 1:]:
                self.assertFalse(card.geometry().intersects(other.geometry()))
        cards[-1].click()
        self.assertIs(notes.views.currentWidget(), notes.detail)
        self.assertTrue(notes.editor.isReadOnly())

    def _open_pet(self, path=None, **controller_options):
        if path is None:
            directory = TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            path = Path(directory.name) / "tasks.sqlite3"
        window = PetWindow(self.sprites)
        self.addCleanup(window.deleteLater)
        controller = PetController(window, Random(3), TaskStore(path), **controller_options)
        self.addCleanup(controller.dashboard.hide)
        self.addCleanup(controller.focus_overlay.hide)
        self.addCleanup(controller.dashboard.focus_page.timer.stop)
        self.addCleanup(controller.dashboard.notes_page.save_timer.stop)
        self.addCleanup(controller.dashboard.refresh.stop)
        self.addCleanup(controller.dashboard.date_refresh.stop)
        self.addCleanup(controller.dashboard.transition.stop)
        self.addCleanup(controller.dashboard.reaction_timer.stop)
        self.addCleanup(controller.dashboard.reaction_fade.stop)
        self.addCleanup(controller.repaint.stop)
        self.addCleanup(controller.speech.stop)
        self.addCleanup(controller.reminder_timer.stop)
        self.addCleanup(controller.reminder_notice.reject)
        self.addCleanup(controller.next_behavior.stop)
        controller.begin(self.app.primaryScreen())
        window.show()
        self.addCleanup(window.close)
        return window, controller
