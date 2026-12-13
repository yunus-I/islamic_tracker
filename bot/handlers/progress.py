from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.database.database import Database
from bot.keyboards.progress import progress_keyboard
from bot.utils.progress import percent_change, period_bounds, progress_bar


router = Router()


def local_today(timezone_name: str):
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Africa/Addis_Ababa")
    return datetime.now(timezone).date()


def fard_percent(summary: dict) -> int:
    possible = summary["fard_tracked_days"] * 5
    if possible == 0:
        return -1
    return round(summary["fard_completed"] * 100 / possible)


def register(database: Database) -> None:
    async def report(callback_or_message, telegram_id: int, period: str) -> None:
        user = await database.get_user(telegram_id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        today = local_today(timezone_name)

        if period == "yesterday":
            yesterday = today.fromordinal(today.toordinal() - 1)
            current_start = current_end = yesterday
            previous_start = previous_end = yesterday.fromordinal(yesterday.toordinal() - 1)
        else:
            bounds = period_bounds(today, "today" if period == "today" else period)
            current_start, current_end, previous_start, previous_end = bounds

        current = await database.get_progress_summary(
            telegram_id, current_start.isoformat(), current_end.isoformat()
        )
        previous = await database.get_progress_summary(
            telegram_id, previous_start.isoformat(), previous_end.isoformat()
        )

        current_fard = fard_percent(current)
        previous_fard = fard_percent(previous)
        fard_text = "No Fard history recorded for this period"
        if current_fard >= 0:
            fard_text = f"Fard: {progress_bar(current_fard)} {current_fard}%"

        summary = (
            f"<b>Progress — {period.title()}</b>\n\n"
            f"{fard_text}\n"
            f"Sunnah: {current['sunnah_completed']} completed activity record(s)"
        )
        if current["sunnah_tracked_days"]:
            summary += f" across {current['sunnah_tracked_days']} tracked day(s)"
        else:
            summary += " — no recorded history"

        summary += f"\nOthers: {current['others_completed']} completed activity record(s)"
        if current["others_tracked_days"]:
            summary += f" across {current['others_tracked_days']} tracked day(s)"
        else:
            summary += " — no recorded history"

        if current_fard >= 0 and previous_fard >= 0:
            summary += f"\n\nComparison: {percent_change(current_fard, previous_fard)}"
        elif period in {"today", "yesterday", "week", "month", "year"}:
            summary += "\n\nThere is not enough Fard history for a previous-period comparison."

        if hasattr(callback_or_message, "edit_text"):
            await callback_or_message.edit_text(summary, reply_markup=progress_keyboard())
        else:
            await callback_or_message.answer(summary, reply_markup=progress_keyboard())

    @router.message(Command("progress"))
    async def progress_command(message: Message) -> None:
        if message.from_user:
            await report(message, message.from_user.id, "today")

    @router.callback_query(F.data == "progress")
    async def progress_menu(callback: CallbackQuery) -> None:
        await callback.answer()
        if callback.from_user:
            await report(callback.message, callback.from_user.id, "today")

    @router.callback_query(F.data.startswith("progress:"))
    async def progress_period(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        period = callback.data.rsplit(":", 1)[1]
        await callback.answer()
        await report(callback.message, callback.from_user.id, period)
