import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.database.database import Database
from bot.handlers import fard, others, progress, settings, start, sunnah
from bot.scheduler.reminders import ReminderScheduler
from config import get_settings


async def main() -> None:
    project_settings = get_settings()
    logging.basicConfig(
        level=project_settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    database = Database(project_settings.database_path)
    await database.initialize()

    bot = Bot(token=project_settings.bot_token)
    reminder_scheduler = ReminderScheduler(bot, database)
    reminder_scheduler.start()
    await reminder_scheduler.rebuild()

    dispatcher = Dispatcher()

    start.register(database)
    fard.register(database)
    sunnah.register(database)
    others.register(database)
    settings.register(database, reminder_scheduler)
    progress.register(database)
    dispatcher.include_router(start.router)
    dispatcher.include_router(fard.router)
    dispatcher.include_router(sunnah.router)
    dispatcher.include_router(others.router)
    dispatcher.include_router(settings.router)
    dispatcher.include_router(progress.router)

    logging.getLogger(__name__).info("Starting Telegram polling")
    try:
        await dispatcher.start_polling(bot)
    finally:
        reminder_scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
