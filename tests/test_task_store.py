import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from desktop_buddy.task_store import MAX_TITLE_LENGTH, Progress, Task, TaskStore


class TaskStoreTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "user-data" / "tasks.sqlite3"
        self.store = TaskStore(self.path)

    def test_retired_characters_load_their_replacements(self):
        reopened = TaskStore(self.path)
        for previous, replacement in (("beep", "pebble"), ("mochi", "miso")):
            self.store.set_selected_character(previous)
            self.assertEqual(reopened.selected_character(), replacement)
        reopened.set_selected_character("puff")
        self.assertEqual(TaskStore(self.path).selected_character(), "puff")

    def test_tasks_survive_reopening_and_can_be_edited_reopened_and_deleted(self):
        key = self.store.add("  Confirm supplier's dispatch  ")
        self.assertEqual(TaskStore(self.path).list_tasks(), [Task(key, "Confirm supplier's dispatch", None)])
        completed_on = date(2026, 12, 12)
        self.assertTrue(self.store.rename(key, "Confirm revised dispatch"))
        self.assertTrue(self.store.set_completed(key, completed_on))
        self.assertEqual(TaskStore(self.path).list_tasks(), [Task(key, "Confirm revised dispatch", completed_on)])
        self.assertTrue(self.store.set_completed(key, None))
        self.assertIsNone(TaskStore(self.path).list_tasks()[0].completed_on)
        self.assertTrue(self.store.delete(key))
        self.assertEqual(TaskStore(self.path).list_tasks(), [])
        self.assertFalse(self.store.rename(key, "Missing"))
        self.assertFalse(self.store.set_completed(key, completed_on))
        self.assertFalse(self.store.delete(key))

    def test_pending_first_and_completed_sorted_by_date(self):
        old = self.store.add("Old")
        current = self.store.add("Current")
        pending = self.store.add("Pending")
        self.store.set_completed(old, date(2026, 12, 11))
        self.store.set_completed(current, date(2026, 12, 12))
        self.assertEqual([task.id for task in self.store.list_tasks()], [pending, current, old])

    def test_blank_and_oversized_titles_are_rejected(self):
        for title in ("  \t", "a" * (MAX_TITLE_LENGTH + 1)):
            with self.subTest(title=title):
                with self.assertRaises(ValueError):
                    self.store.add(title)
        key = self.store.add("a" * MAX_TITLE_LENGTH)
        with self.assertRaises(ValueError):
            self.store.rename(key, "")
        self.assertEqual(self.store.list_tasks()[0].title, "a" * MAX_TITLE_LENGTH)

    def test_reminders_survive_reopening_and_are_claimed_once(self):
        due = datetime(2026, 12, 19, 9, 30)
        task = self.store.add("Prepare order")
        self.assertTrue(self.store.set_reminder(task, due))
        reopened = TaskStore(self.path)
        self.assertEqual(reopened.list_tasks()[0].reminder_at, due)
        self.assertEqual(reopened.claim_due_reminders(due - timedelta(seconds=1)), [])
        notices = reopened.claim_due_reminders(due)
        self.assertEqual([notice.title for notice in notices], ["Prepare order"])
        self.assertTrue(notices[0].reminder_notified)
        self.assertEqual(self.store.claim_due_reminders(due + timedelta(hours=1)), [])
        self.assertTrue(self.store.set_reminder(task, due + timedelta(days=1)))
        self.assertEqual(len(self.store.claim_due_reminders(due + timedelta(days=2))), 1)

    def test_reminder_remove_and_completion_cancel(self):
        due = datetime(2026, 12, 19, 9, 30)
        first = self.store.add("First")
        second = self.store.add("Second")
        third = self.store.add("Third")
        for task in (first, second, third):
            self.assertTrue(self.store.set_reminder(task, due))
        self.assertTrue(self.store.set_reminder(first, None))
        self.assertTrue(self.store.set_completed(second, due.date()))
        self.assertTrue(self.store.delete(third))
        self.assertEqual(self.store.claim_due_reminders(due), [])
        self.assertFalse(self.store.set_reminder(second, due))
        self.assertTrue(self.store.set_completed(second, None))
        self.assertIsNone(next(t for t in self.store.list_tasks() if t.id == second).reminder_at)

    def test_progress_imports_old_completions_and_awards_each_task_once(self):
        legacy_task = self.store.add("Already completed before the update")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE tasks SET completed_on = '2026-12-10' WHERE id = ?", (legacy_task,))

        fourth_day = date(2026, 12, 13)
        self.assertTrue(self.store.delete(legacy_task))
        self.assertEqual(self.store.progress(fourth_day), Progress(10, 0, 1))
        for day in (11, 11, 12, 12):
            task = self.store.add("New task")
            self.assertTrue(self.store.set_completed(task, date(2026, 12, day)))
            self.assertTrue(self.store.set_completed(task, None))
            self.assertTrue(self.store.set_completed(task, fourth_day))

        reopened = TaskStore(self.path)
        progress = reopened.progress(fourth_day)
        self.assertEqual(progress, Progress(50, 3, 3))
        self.assertEqual(progress.level, 2)
        self.assertEqual(reopened.progress(date(2026, 12, 14)), Progress(50, 0, 3))

    def test_backup_restore_round_trip_including_settings_and_reminders(self):
        task = self.store.add("Saved task")
        due = datetime(2026, 12, 24, 10)
        self.store.set_reminder(task, due)
        self.store.set_selected_character("puff")
        done = self.store.add("Completed")
        self.store.set_completed(done, date(2026, 12, 23))
        snapshot = self.store.backup(self.path.parent / "snapshot.sqlite3")
        self.store.rename(task, "Edited after backup")
        self.store.set_selected_character("bao")
        recovery = self.store.restore(snapshot)
        self.assertEqual(self.store.list_tasks()[0].title, "Saved task")
        self.assertEqual(self.store.list_tasks()[0].reminder_at, due)
        self.assertEqual(self.store.selected_character(), "puff")
        self.assertEqual(self.store.progress(date(2026, 12, 23)).xp, 10)
        self.assertEqual(TaskStore(recovery).list_tasks()[0].title, "Edited after backup")
        self.assertEqual(TaskStore(recovery).selected_character(), "bao")

    def test_bad_backup_and_active_database_are_rejected(self):
        self.store.add("Keep this")
        unrelated = self.path.parent / "other.sqlite3"
        with closing(sqlite3.connect(unrelated)) as conn:
            conn.execute("CREATE TABLE unrelated (value TEXT)")
        with self.assertRaises(ValueError):
            self.store.restore(unrelated)
        with self.assertRaises(ValueError):
            self.store.backup(self.path)
        with self.assertRaises(ValueError):
            self.store.restore(self.path)
        self.assertEqual(self.store.list_tasks()[0].title, "Keep this")

    def test_notes_and_individual_names_survive_backup_and_restore(self):
        note = self.store.add_note("Work", "First line\nSecond line")
        self.store.set_pet_name("miso", "Chiku")
        self.store.set_pet_name("nori", "Luna")
        snapshot = self.store.backup(self.path.parent / "notes-backup.sqlite3")
        self.store.update_note(note, "Changed", "New text")
        self.store.set_pet_name("miso", "")
        recovery = self.store.restore(snapshot)
        self.assertEqual(self.store.list_notes()[0].title, "Work")
        self.assertEqual(self.store.list_notes()[0].body, "First line\nSecond line")
        self.assertEqual(self.store.pet_name("miso"), "Chiku")
        self.assertEqual(self.store.pet_name("nori"), "Luna")
        self.assertEqual(TaskStore(recovery).list_notes()[0].title, "Changed")
        self.assertTrue(self.store.delete_note(note))
        self.assertEqual(self.store.list_notes(), [])
