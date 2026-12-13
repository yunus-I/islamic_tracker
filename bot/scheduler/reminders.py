from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot.database.database import Database


class ReminderScheduler:
    def __init__(self, bot: Bot, database: Database) -> None:
        self.bot = bot
        self.database = database
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.start()

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    async def rebuild(self) -> None:
        self.scheduler.remove_all_jobs()
        settings = await self.database.get_all_enabled_reminders()
        for item in settings:
            self.add_reminder(
                int(item["telegram_id"]),
                item["category"],
                item["reminder_time"],
                item["timezone"],
            )

    def add_reminder(self, telegram_id: int, category: str, reminder_time: str, timezone_name: str) -> None:
        try:
            hour, minute = (int(part) for part in reminder_time.split(":"))
            if hour < 0 or hour > 23 or minute < 0 or minute > 59:
                raise ValueError
        except (AttributeError, ValueError):
            return

        try:
            timezone = ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            timezone = ZoneInfo("Africa/Addis_Ababa")

        job_id = f"reminder:{telegram_id}:{category}"
        self.scheduler.add_job(
            self.send_reminder,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=timezone),
            id=job_id,
            replace_existing=True,
            args=[telegram_id, category, timezone_name],
            max_instances=1,
        )

    def remove_reminder(self, telegram_id: int, category: str) -> None:
        job_id = f"reminder:{telegram_id}:{category}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)

    async def send_reminder(self, telegram_id: int, category: str, timezone_name: str) -> None:
        try:
            timezone = ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            timezone = ZoneInfo("Africa/Addis_Ababa")

        local_date = datetime.now(timezone).date().isoformat()
        claimed = await self.database.claim_reminder_delivery(telegram_id, category, local_date)
        if not claimed:
            return

        labels = {"fard": "Fard", "sunnah": "Sunnah", "others": "Others"}
        label = labels[category]
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"Open {label}", callback_data=f"category:{category}")
        ]])
        try:
            await self.bot.send_message(
                chat_id=telegram_id,
                text=f"Your {label} checklist is waiting for you. Have you completed today's activities?",
                reply_markup=keyboard,
            )
        except TelegramAPIError:
            return
