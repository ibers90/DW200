from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import sqlite3
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Subscriber:
    telegram_id: int
    username: str | None
    first_name: str | None
    is_active: bool

    @property
    def display_name(self) -> str:
        if self.username:
            return f"@{self.username}"
        if self.first_name:
            return self.first_name
        return str(self.telegram_id)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def init(self) -> None:
        with self.connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS subscribers (
                    telegram_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    is_active BOOLEAN,
                    created_at DATETIME,
                    updated_at DATETIME
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
                """
            )
            self._ensure_state(db, "current_word_index", "0")
            self._ensure_state(db, "last_sent_date", "")
            self._ensure_state(db, "words_finished", "0")

    def _ensure_state(self, db: sqlite3.Connection, key: str, value: str) -> None:
        db.execute(
            "INSERT OR IGNORE INTO state (key, value) VALUES (?, ?)",
            (key, value),
        )

    def set_subscriber(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str | None,
        is_active: bool,
    ) -> None:
        now = datetime.utcnow().isoformat(timespec="seconds")
        username = username.lstrip("@") if username else None
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO subscribers (
                    telegram_id, username, first_name, is_active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at
                """,
                (telegram_id, username, first_name, int(is_active), now, now),
            )

    def deactivate_subscriber(self, telegram_id: int) -> None:
        now = datetime.utcnow().isoformat(timespec="seconds")
        with self.connect() as db:
            db.execute(
                "UPDATE subscribers SET is_active = 0, updated_at = ? WHERE telegram_id = ?",
                (now, telegram_id),
            )

    def get_subscriber(self, telegram_id: int) -> Subscriber | None:
        with self.connect() as db:
            row = db.execute(
                """
                SELECT telegram_id, username, first_name, is_active
                FROM subscribers
                WHERE telegram_id = ?
                """,
                (telegram_id,),
            ).fetchone()
        return self._row_to_subscriber(row) if row else None

    def active_subscribers(self) -> list[Subscriber]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT telegram_id, username, first_name, is_active
                FROM subscribers
                WHERE is_active = 1
                ORDER BY telegram_id
                """
            ).fetchall()
        return [self._row_to_subscriber(row) for row in rows]

    def subscribers_by_usernames(self, usernames: Iterable[str]) -> list[Subscriber]:
        normalized = [username.lstrip("@").lower() for username in usernames if username]
        if not normalized:
            return []
        placeholders = ",".join("?" for _ in normalized)
        with self.connect() as db:
            rows = db.execute(
                f"""
                SELECT telegram_id, username, first_name, is_active
                FROM subscribers
                WHERE lower(username) IN ({placeholders})
                ORDER BY telegram_id
                """,
                normalized,
            ).fetchall()
        return [self._row_to_subscriber(row) for row in rows]

    def active_count(self) -> int:
        with self.connect() as db:
            row = db.execute(
                "SELECT COUNT(*) AS count FROM subscribers WHERE is_active = 1"
            ).fetchone()
        return int(row["count"])

    def get_state(self, key: str, default: str = "") -> str:
        with self.connect() as db:
            row = db.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def set_state(self, key: str, value: str) -> None:
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO state (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def current_word_index(self) -> int:
        return int(self.get_state("current_word_index", "0") or "0")

    def set_current_word_index(self, index: int) -> None:
        self.set_state("current_word_index", str(max(index, 0)))

    def last_sent_date(self) -> str:
        return self.get_state("last_sent_date", "")

    def set_last_sent_date(self, value: str) -> None:
        self.set_state("last_sent_date", value)

    def words_finished(self) -> bool:
        return self.get_state("words_finished", "0") == "1"

    def set_words_finished(self, value: bool) -> None:
        self.set_state("words_finished", "1" if value else "0")

    def _row_to_subscriber(self, row: sqlite3.Row) -> Subscriber:
        return Subscriber(
            telegram_id=int(row["telegram_id"]),
            username=row["username"],
            first_name=row["first_name"],
            is_active=bool(row["is_active"]),
        )
