from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import load_config
from database import Database
from handlers import create_router
from scheduler import WordSender, create_scheduler, send_missed_word_if_needed
from words import WordsRepository


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    config = load_config()
    db = Database(config.database_path)
    db.init()
    words = WordsRepository(config.words_file)

    bot = Bot(config.bot_token)
    sender = WordSender(bot, db, words, config)
    dispatcher = Dispatcher()
    dispatcher.include_router(create_router(config, db, words, sender))

    scheduler = create_scheduler(sender, config)
    scheduler.start()

    logger.info("DW200 words bot started")
    await send_missed_word_if_needed(sender, config)

    try:
        await dispatcher.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
