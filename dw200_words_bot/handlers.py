from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from config import Config
from database import Database
from scheduler import WordSender
from words import WordsRepository


logger = logging.getLogger(__name__)

NO_ACCESS = "У вас нет доступа к этому боту."


def _username(message: Message) -> str | None:
    username = message.from_user.username if message.from_user else None
    return username.lstrip("@").lower() if username else None


def _has_access(message: Message, config: Config) -> bool:
    username = _username(message)
    return bool(username and username in config.allowed_usernames)


def _is_admin(message: Message, config: Config) -> bool:
    username = _username(message)
    return bool(username and username in config.admin_usernames)


async def _deny(message: Message) -> None:
    await message.answer(NO_ACCESS)


def create_router(
    config: Config,
    db: Database,
    words: WordsRepository,
    sender: WordSender,
) -> Router:
    router = Router()

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        if not _has_access(message, config):
            await _deny(message)
            return
        user = message.from_user
        db.set_subscriber(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
            is_active=True,
        )
        logger.info("User subscribed: @%s", user.username)
        await message.answer("Вы подписаны на ежедневные слова DW200.")

    @router.message(Command("stop"))
    async def stop(message: Message) -> None:
        if not _has_access(message, config):
            await _deny(message)
            return
        db.deactivate_subscriber(message.from_user.id)
        logger.info("User unsubscribed: @%s", message.from_user.username)
        await message.answer("Вы отписаны от ежедневных слов DW200.")

    @router.message(Command("status"))
    async def status(message: Message) -> None:
        if not _has_access(message, config):
            await _deny(message)
            return
        subscriber = db.get_subscriber(message.from_user.id)
        active = bool(subscriber and subscriber.is_active)
        index = db.current_word_index()
        current_number = min(index + 1, words.total) if words.total else 0
        await message.answer(
            "Статус DW200\n\n"
            f"Подписка: {'активна' if active else 'не активна'}\n"
            f"Текущее слово: {current_number}\n"
            f"Осталось слов: {words.remaining_from(index)}"
        )

    @router.message(Command("today"))
    async def today(message: Message) -> None:
        if not _has_access(message, config):
            await _deny(message)
            return
        word = await sender.send_current_word_to_user(message.chat.id)
        if word is None:
            await message.answer("Список слов пуст.")

    @router.message(Command("help"))
    async def help_command(message: Message) -> None:
        if not _has_access(message, config):
            await _deny(message)
            return
        await message.answer(
            "Команды DW200\n\n"
            "/start — подписаться на ежедневные слова\n"
            "/stop — отписаться\n"
            "/status — показать статус\n"
            "/today — получить текущее слово\n"
            "/help — показать команды\n\n"
            "Админ-команды:\n"
            "/send_now — отправить следующее слово всем подписчикам\n"
            "/reload_words — перечитать words.txt\n"
            "/progress — показать прогресс"
        )

    @router.message(Command("send_now"))
    async def send_now(message: Message) -> None:
        if not _has_access(message, config) or not _is_admin(message, config):
            await _deny(message)
            return
        logger.info("Manual admin send requested by @%s", message.from_user.username)
        await sender.send_next_word_to_all("manual admin", update_last_sent_date=False)
        await message.answer("Рассылка запущена.")

    @router.message(Command("reload_words"))
    async def reload_words(message: Message) -> None:
        if not _has_access(message, config) or not _is_admin(message, config):
            await _deny(message)
            return
        count = words.reload()
        if db.current_word_index() < count:
            db.set_words_finished(False)
        logger.info("Words reloaded by @%s: %s words", message.from_user.username, count)
        await message.answer(f"Список слов перечитан. Слов: {count}.")

    @router.message(Command("progress"))
    async def progress(message: Message) -> None:
        if not _has_access(message, config) or not _is_admin(message, config):
            await _deny(message)
            return
        index = db.current_word_index()
        await message.answer(
            "Прогресс DW200\n\n"
            f"Текущий индекс: {index}\n"
            f"Осталось слов: {words.remaining_from(index)}\n"
            f"Активных подписчиков: {db.active_count()}"
        )

    return router
