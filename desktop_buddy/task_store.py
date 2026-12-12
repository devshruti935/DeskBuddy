"""SQLite persistence for the dashboard task list."""

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path


MAX_TITLE_LENGTH = 160


@dataclass(frozen=True)
class Task:
    id: int
    title: str
    completed_on: date | None


class TaskStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=1.0)) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    completed_on TEXT
                )
            """)
            yield connection

    def list_tasks(self) -> list[Task]:
        with self._connect() as connection:
            results = connection.execute("""
                SELECT id, title, completed_on FROM tasks
                ORDER BY completed_on IS NOT NULL, completed_on DESC, id
            """)
            return [
                Task(task_id, title, date.fromisoformat(completed_on) if completed_on else None)
                for task_id, title, completed_on in results
            ]

    @staticmethod
    def _title(value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a task name.")
        if len(value) > MAX_TITLE_LENGTH:
            raise ValueError(f"Use {MAX_TITLE_LENGTH} characters or fewer.")
        return value

    def add(self, title: str) -> int:
        title = self._title(title)
        with self._connect() as connection:
            result = connection.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            return result.lastrowid

    def rename(self, task_id: int, title: str) -> bool:
        title = self._title(title)
        with self._connect() as connection:
            result = connection.execute(
                "UPDATE tasks SET title = ? WHERE id = ?", (title, task_id)
            )
            return result.rowcount == 1

    def set_completed(self, task_id: int, completed_on: date | None) -> bool:
        with self._connect() as connection:
            result = connection.execute(
                "UPDATE tasks SET completed_on = ? WHERE id = ?",
                (completed_on.isoformat() if completed_on else None, task_id),
            )
            return result.rowcount == 1

    def delete(self, task_id: int) -> bool:
        with self._connect() as connection:
            result = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return result.rowcount == 1
