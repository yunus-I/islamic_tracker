from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.database.database import Database
from bot.keyboards.fard import PRAYERS, fard_keyboard


router = Router()


def local_today(timezone_name: str) -> str:
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Africa/Addis_Ababa")
    return datetime.now(timezone).date().isoformat()


def register(database: Database) -> None:
    async def render_fard(callback: CallbackQuery) -> None:
        if not callback.from_user or not callback.message:
            await callback.answer("This action is unavailable.", show_alert=True)
            return

        await database.upsert_user(callback.from_user.id)
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        local_date = local_today(timezone_name)
        status = await database.get_fard_status(callback.from_user.id, local_date)
        completed = sum(status.values())
        percent = round(completed * 100 / len(PRAYERS))

        await callback.message.edit_text(
            f"<b>Fard prayers</b>\n\n{completed}/{len(PRAYERS)} completed ({percent}%)",
            reply_markup=fard_keyboard(status),
        )

    @router.callback_query(F.data == "category:fard")
    async def show_fard(callback: CallbackQuery) -> None:
        await callback.answer()
        await render_fard(callback)

    @router.callback_query(F.data.startswith("fard:toggle:"))
    async def toggle_fard(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return

        prayer_name = callback.data.split(":", 2)[2].title()
        if prayer_name not in PRAYERS:
            await callback.answer("Unknown prayer.", show_alert=True)
            return

        await database.upsert_user(callback.from_user.id)
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        local_date = local_today(timezone_name)
        await database.toggle_fard(callback.from_user.id, prayer_name, local_date)
        await callback.answer()
        await render_fard(callback)
