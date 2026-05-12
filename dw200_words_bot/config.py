from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
import os


BASE_DIR = Path(__file__).resolve().parent


def _split_usernames(value: str) -> set[str]:
    return {
        username.strip().lstrip("@").lower()
        for username in value.split(",")
        if username.strip()
    }


@dataclass(frozen=True)
class Config:
    bot_token: str
    allowed_usernames: set[str]
    admin_usernames: set[str]
    words_file: Path
    timezone: str
    send_hour: int
    send_minute: int
    database_path: Path


def load_config() -> Config:
    load_dotenv(BASE_DIR / ".env")

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    words_file = Path(os.getenv("WORDS_FILE", "words.txt"))
    if not words_file.is_absolute():
        words_file = BASE_DIR / words_file

    database_path = Path(os.getenv("DATABASE_PATH", "bot.db"))
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path

    return Config(
        bot_token=bot_token,
        allowed_usernames=_split_usernames(os.getenv("ALLOWED_USERNAMES", "")),
        admin_usernames=_split_usernames(os.getenv("ADMIN_USERNAMES", "")),
        words_file=words_file,
        timezone=os.getenv("TIMEZONE", "Europe/Moscow").strip() or "Europe/Moscow",
        send_hour=int(os.getenv("SEND_HOUR", "9")),
        send_minute=int(os.getenv("SEND_MINUTE", "0")),
        database_path=database_path,
    )
