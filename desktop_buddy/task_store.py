"""SQLite persistence for the dashboard task list."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile


MAX_TITLE_LENGTH = 160
MAX_NOTE_TITLE = 80
MAX_NOTE_BODY = 100000
MAX_PET_NAME = 24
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
class Note:
    id: int
    title: str
    body: str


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

    def backup(self, destination: Path) -> Path:
        """Take a consistent SQLite snapshot without copying a live journal."""
        destination = Path(destination).resolve()
        if destination == self.path.resolve() or (destination.exists() and self.path.exists()
                                                   and destination.samefile(self.path)):
            raise ValueError("Choose a backup file separate from the active database.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=destination.parent, prefix=".deskbuddy-", suffix=".sqlite3", delete=False) as tmp:
            temporary = Path(tmp.name)
        try:
            with self._connect() as source, closing(sqlite3.connect(temporary)) as target:
                source.backup(target)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination

    @staticmethod
    def _validate_backup(connection):
        connection.execute("PRAGMA trusted_schema = OFF")
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("This database is damaged.")
        expected = {"tasks": {"id", "title", "completed_on"},
                    "task_reminders": {"task_id", "due_at", "notified"},
                    "settings": {"name", "value"},
                    "task_completions": {"task_id", "earned_on"},
                    "notes": {"id", "title", "body"}}
        tables = {name: kind for name, kind in connection.execute(
            "SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view', 'trigger') AND name NOT LIKE 'sqlite_%'")}
        if "tasks" not in tables or any(name not in expected or kind != "table" for name, kind in tables.items()):
            raise ValueError("This is not a supported DeskBuddy backup.")
        for table in tables:
            columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
            if not expected[table].issubset(columns):
                raise ValueError("This is not a supported DeskBuddy backup.")
        for title, completed in connection.execute("SELECT title, completed_on FROM tasks"):
            TaskStore._title(title)
            if completed:
                date.fromisoformat(completed)
        if "task_reminders" in tables:
            for (due,) in connection.execute("SELECT due_at FROM task_reminders"):
                datetime.fromisoformat(due)
        if "task_completions" in tables:
            for (earned,) in connection.execute("SELECT earned_on FROM task_completions"):
                date.fromisoformat(earned)

        if "notes" in tables:
            for title, body in connection.execute("SELECT title, body FROM notes"):
                TaskStore._note_values(title, body)

    def restore(self, source: Path) -> Path:
        """Restore a validated backup and retain a recovery copy of current data."""
        source = Path(source).resolve()
        if not source.is_file() or source == self.path.resolve() or (self.path.exists() and source.samefile(self.path)):
            raise ValueError("Choose an existing, separate DeskBuddy backup.")
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1.0)) as backup:
            self._validate_backup(backup)
            recovery = self.path.parent / ("before-restore-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".sqlite3")
            self.backup(recovery)
            with closing(sqlite3.connect(self.path, timeout=1.0)) as target:
                backup.backup(target)
        return recovery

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

    @staticmethod
    def _ensure_notes(connection):
        connection.execute("""CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL
        )""")

    @staticmethod
    def _note_values(title, body):
        if not isinstance(title, str) or not isinstance(body, str):
            raise ValueError("Notes must contain plain text.")
        title = title.strip() or "Untitled note"
        if len(title) > MAX_NOTE_TITLE or len(body) > MAX_NOTE_BODY:
            raise ValueError(f"Use at most {MAX_NOTE_TITLE} title and {MAX_NOTE_BODY:,} body characters.")
        return title, body

    def list_notes(self):
        with self._connect() as connection:
            self._ensure_notes(connection)
            return [Note(*row) for row in connection.execute("SELECT id, title, body FROM notes ORDER BY id DESC")]

    def add_note(self, title="Untitled note", body=""):
        title, body = self._note_values(title, body)
        with self._connect() as connection:
            self._ensure_notes(connection)
            return connection.execute("INSERT INTO notes (title, body) VALUES (?, ?)", (title, body)).lastrowid

    def update_note(self, note_id, title, body):
        title, body = self._note_values(title, body)
        with self._connect() as connection:
            self._ensure_notes(connection)
            return connection.execute("UPDATE notes SET title = ?, body = ? WHERE id = ?", (title, body, note_id)).rowcount == 1

    def delete_note(self, note_id):
        with self._connect() as connection:
            self._ensure_notes(connection)
            return connection.execute("DELETE FROM notes WHERE id = ?", (note_id,)).rowcount == 1

    def pet_name(self, character_id):
        return self._get_setting("pet_name:" + (character_id or "legacy")) or None

    def set_pet_name(self, character_id, name):
        name = name.strip()
        if len(name) > MAX_PET_NAME or not all(c.isprintable() for c in name):
            raise ValueError(f"Use a name of up to {MAX_PET_NAME} printable characters.")
        self._set_setting("pet_name:" + (character_id or "legacy"), name)

    def selected_character(self) -> str | None:
        selected = self._get_setting("selected_character")
        return RETIRED_CHARACTERS.get(selected, selected)

    def set_selected_character(self, character_id: str):
        self._set_setting("selected_character", character_id)

    def stationary(self) -> bool:
        return self._get_setting("stationary") == "1"

    def set_stationary(self, enabled: bool):
        self._set_setting("stationary", "1" if enabled else "0")

    def automatic_updates(self) -> bool:
        return self._get_setting("automatic_updates") != "0"

    def set_automatic_updates(self, enabled: bool):
        self._set_setting("automatic_updates", "1" if enabled else "0")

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
