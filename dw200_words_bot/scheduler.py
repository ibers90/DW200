from __future__ import annotations

from datetime import datetime, time, timedelta
import logging
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from config import Config
from database import Database, Subscriber
from words import WordsRepository


logger = logging.getLogger(__name__)

MESSAGE_TEMPLATE = """Интерпретируйте слово как абстрактное произведение в скетчбуке. Используйте одну страницу или весь разворот. Подписывайте работу этим словом и датой.

Используйте в основном три варианта инструмента: мягкий графитовый карандаш 6B, линер 0,4–0,5 и маркер с круглым пишущим наконечником или мягкой кистевой насадкой (браш-пен).

Материалы, инструменты и техники должны образно соответствовать тому, как вы понимаете слово. Подписывайте работу словом и датой.

{word}"""

LAST_WORD_LINE = "Это было последнее слово"


def build_word_message(word: str, is_last: bool = False) -> str:
    message = MESSAGE_TEMPLATE.format(word=word)
    if is_last:
        message = f"{message}\n\n{LAST_WORD_LINE}"
    return message


class WordSender:
    def __init__(
        self,
        bot: Bot,
        db: Database,
        words: WordsRepository,
        config: Config,
    ) -> None:
        self.bot = bot
        self.db = db
        self.words = words
        self.config = config
        self.timezone = ZoneInfo(config.timezone)

    async def send_current_word_to_user(self, telegram_id: int) -> str | None:
        index = self.db.current_word_index()
        word = self.words.word_at(index)
        if word is None:
            return None
        await self.bot.send_message(
            telegram_id,
            build_word_message(word, self.words.is_last_index(index)),
        )
        return word

    async def send_next_word_to_all(
        self,
        source: str,
        sent_date: str | None = None,
        update_last_sent_date: bool = True,
    ) -> None:
        if self.db.words_finished():
            logger.info("Words list is already finished; skipping %s send", source)
            return

        index = self.db.current_word_index()
        word = self.words.word_at(index)
        if word is None:
            logger.error("Words file is empty; cannot send %s message", source)
            return

        is_last = self.words.is_last_index(index)
        subscribers = self.db.active_subscribers()
        if not subscribers:
            logger.info("%s send skipped: no active subscribers", source)
            return

        text = build_word_message(word, is_last)
        delivered: list[Subscriber] = []

        for subscriber in subscribers:
            try:
                await self.bot.send_message(subscriber.telegram_id, text)
                delivered.append(subscriber)
            except TelegramAPIError:
                logger.exception(
                    "Telegram API error while sending to %s",
                    subscriber.display_name,
                )

        self.db.set_current_word_index(index + 1)
        if update_last_sent_date:
            self.db.set_last_sent_date(
                sent_date or datetime.now(self.timezone).date().isoformat()
            )

        if is_last:
            self.db.set_words_finished(True)
            logger.info("Words list finished after sending: %s", word)

        logger.info(
            "%s send completed: word=%s delivered=%s",
            source,
            word,
            len(delivered),
        )
        await self.send_admin_report(word, delivered)

    async def send_admin_report(self, word: str, delivered: list[Subscriber]) -> None:
        admins = self.db.subscribers_by_usernames(self.config.admin_usernames)
        if not admins:
            logger.warning("No known admin chat IDs; admin report was not sent")
            return

        users = "\n".join(user.display_name for user in delivered) or "нет"
        report = (
            "Рассылка DW200 выполнена\n\n"
            f"Слово:\n{word}\n\n"
            f"Получили:\n{len(delivered)}\n\n"
            f"Пользователи:\n{users}"
        )

        for admin in admins:
            try:
                await self.bot.send_message(admin.telegram_id, report)
            except TelegramAPIError:
                logger.exception("Telegram API error while sending admin report")


def latest_due_date(config: Config) -> str:
    timezone = ZoneInfo(config.timezone)
    now = datetime.now(timezone)
    today_send_at = datetime.combine(
        now.date(),
        time(hour=config.send_hour, minute=config.send_minute),
        timezone,
    )
    due_date = now.date() if now >= today_send_at else now.date() - timedelta(days=1)
    return due_date.isoformat()


async def send_missed_word_if_needed(sender: WordSender, config: Config) -> None:
    due_date = latest_due_date(config)
    if sender.db.last_sent_date() != due_date and not sender.db.words_finished():
        logger.info("Missed scheduled send detected for %s; sending one word now", due_date)
        await sender.send_next_word_to_all("startup catch-up", sent_date=due_date)


def create_scheduler(sender: WordSender, config: Config) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=config.timezone)
    scheduler.add_job(
        sender.send_next_word_to_all,
        CronTrigger(
            hour=config.send_hour,
            minute=config.send_minute,
            timezone=config.timezone,
        ),
        kwargs={"source": "daily scheduled"},
        id="daily_word_send",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    return scheduler
