"""SQLite persistence for the dashboard task list."""

import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


MAX_TITLE_LENGTH = 160
XP_PER_TASK = 10
XP_PER_LEVEL = 50
RETIRED_CHARACTERS = {"beep": "pebble", "mochi": "miso"}


@dataclass(frozen=True)
class Task:
    id: int
    title: str
    completed_on: date | None
    reminder_at: datetime | None = None
    reminder_notified: bool = False


@dataclass(frozen=True)
class Progress:
    xp: int
    streak: int
    best_streak: int

    @property
    def level(self) -> int:
        return self.xp // XP_PER_LEVEL + 1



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
            connection.execute("""
                CREATE TABLE IF NOT EXISTS task_reminders (
                    task_id INTEGER PRIMARY KEY,
                    due_at TEXT NOT NULL,
                    notified INTEGER NOT NULL DEFAULT 0
                )
            """)
            yield connection

    @staticmethod
    def _ensure_settings(connection):
        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                name TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

    def _get_setting(self, name: str) -> str | None:
        with self._connect() as connection:
            self._ensure_settings(connection)
            row = connection.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
            return row[0] if row else None

    def _set_setting(self, name: str, value: str):
        with self._connect() as connection:
            self._ensure_settings(connection)
            connection.execute("""
                INSERT INTO settings (name, value) VALUES (?, ?)
                ON CONFLICT(name) DO UPDATE SET value = excluded.value
            """, (name, value))

    def selected_character(self) -> str | None:
        selected = self._get_setting("selected_character")
        return RETIRED_CHARACTERS.get(selected, selected)

    def set_selected_character(self, character_id: str):
        self._set_setting("selected_character", character_id)

    def stationary(self) -> bool:
        return self._get_setting("stationary") == "1"

    def set_stationary(self, enabled: bool):
        self._set_setting("stationary", "1" if enabled else "0")

    def notification_sound(self) -> bool:
        return self._get_setting("notification_sound") != "0"

    def set_notification_sound(self, enabled: bool):
        self._set_setting("notification_sound", "1" if enabled else "0")

    def appearance(self) -> dict:
        try:
            saved = json.loads(self._get_setting("dashboard_appearance") or "{}")
        except ValueError:
            return {}
        return saved if isinstance(saved, dict) else {}

    def set_appearance(self, values: dict):
        self._set_setting("dashboard_appearance", json.dumps(values))

    @staticmethod
    def _task(row) -> Task:
        task_id, title, completed_on, due_at, notified = row
        return Task(task_id, title, date.fromisoformat(completed_on) if completed_on else None,
                    datetime.fromisoformat(due_at) if due_at else None, bool(notified))

    def list_tasks(self) -> list[Task]:
        with self._connect() as connection:
            results = connection.execute("""
                SELECT t.id, t.title, t.completed_on, r.due_at, r.notified
                FROM tasks t LEFT JOIN task_reminders r ON t.id = r.task_id
                ORDER BY t.completed_on IS NOT NULL, t.completed_on DESC, t.id
            """)
            return [self._task(row) for row in results]

    def set_reminder(self, task_id: int, due_at: datetime | None) -> bool:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            pending = connection.execute(
                "SELECT 1 FROM tasks WHERE id = ? AND completed_on IS NULL", (task_id,)
            ).fetchone()
            if not pending:
                return False
            if due_at is None:
                connection.execute("DELETE FROM task_reminders WHERE task_id = ?", (task_id,))
            else:
                if due_at.tzinfo is not None:
                    raise ValueError("Use a local date and time for the reminder.")
                connection.execute("""
                    INSERT INTO task_reminders (task_id, due_at, notified) VALUES (?, ?, 0)
                    ON CONFLICT(task_id) DO UPDATE SET due_at = excluded.due_at, notified = 0
                """, (task_id, due_at.isoformat(timespec="seconds")))
            return True

    def claim_due_reminders(self, now: datetime) -> list[Task]:
        """Claim due pending reminders once, including reminders overdue at launch."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute("""
                SELECT t.id, t.title, t.completed_on, r.due_at, 1
                FROM task_reminders r JOIN tasks t ON t.id = r.task_id
                WHERE r.notified = 0 AND t.completed_on IS NULL AND r.due_at <= ?
                ORDER BY r.due_at, t.id
            """, (now.isoformat(timespec="seconds"),)).fetchall()
            connection.executemany("UPDATE task_reminders SET notified = 1 WHERE task_id = ?",
                                   [(row[0],) for row in rows])
            return [self._task(row) for row in rows]

    @staticmethod
    def _ensure_completion_history(connection):
        exists = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'task_completions'"
        if connection.execute(exists).fetchone():
            return
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(exists).fetchone():
            return
        connection.execute("""
            CREATE TABLE task_completions (
                task_id INTEGER PRIMARY KEY,
                earned_on TEXT NOT NULL
            )
        """)
        connection.execute("""
            INSERT INTO task_completions (task_id, earned_on)
            SELECT id, completed_on FROM tasks WHERE completed_on IS NOT NULL
        """)

    def progress(self, today: date) -> Progress:
        with self._connect() as connection:
            self._ensure_completion_history(connection)
            days = connection.execute("""
                SELECT earned_on, COUNT(*) FROM task_completions
                WHERE earned_on <= ? GROUP BY earned_on ORDER BY earned_on
            """, (today.isoformat(),)).fetchall()

        earned = run = best = previous = 0
        for earned_on, count in days:
            day = date.fromisoformat(earned_on).toordinal()
            run = run + 1 if previous == day - 1 else 1
            previous = day
            best = max(best, run)
            earned += count
        streak = run if today.toordinal() - previous <= 1 else 0
        return Progress(earned * XP_PER_TASK, streak, best)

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
            self._ensure_completion_history(connection)
            result = connection.execute(
                "UPDATE tasks SET completed_on = ? WHERE id = ?",
                (completed_on.isoformat() if completed_on else None, task_id),
            )
            if result.rowcount and completed_on is not None:
                connection.execute("DELETE FROM task_reminders WHERE task_id = ?", (task_id,))
                connection.execute("""
                    INSERT INTO task_completions (task_id, earned_on) VALUES (?, ?)
                    ON CONFLICT(task_id) DO NOTHING
                """, (task_id, completed_on.isoformat()))
            return result.rowcount == 1

    def delete(self, task_id: int) -> bool:
        with self._connect() as connection:
            self._ensure_completion_history(connection)
            connection.execute("DELETE FROM task_reminders WHERE task_id = ?", (task_id,))
            result = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return result.rowcount == 1
