from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from desktop_buddy.task_store import MAX_TITLE_LENGTH, Task, TaskStore


class TaskStoreTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "user-data" / "tasks.sqlite3"
        self.store = TaskStore(self.path)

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
