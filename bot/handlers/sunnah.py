from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database.database import Database
from bot.keyboards.sunnah import sunnah_keyboard


router = Router()


class SunnahForm(StatesGroup):
    add_name = State()
    rename_name = State()


def local_today(timezone_name: str) -> str:
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Africa/Addis_Ababa")
    return datetime.now(timezone).date().isoformat()


def register(database: Database) -> None:
    async def render_sunnah(callback: CallbackQuery) -> None:
        if not callback.from_user or not callback.message:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        local_date = local_today(timezone_name)
        activities = await database.get_sunnah_status(callback.from_user.id, local_date)
        completed = sum(bool(item["completed"]) for item in activities)
        total = len(activities)
        percent = round(completed * 100 / total) if total else 0
        await callback.message.edit_text(
            f"<b>Sunnah activities</b>\n\n{completed}/{total} completed ({percent}%)",
            reply_markup=sunnah_keyboard(activities),
        )

    @router.callback_query(F.data == "category:sunnah")
    async def show_sunnah(callback: CallbackQuery) -> None:
        await callback.answer()
        await render_sunnah(callback)

    @router.callback_query(F.data.startswith("sunnah:toggle:"))
    async def toggle_activity(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        await database.toggle_sunnah_activity(
            callback.from_user.id, activity_id, local_today(timezone_name)
        )
        await callback.answer()
        await render_sunnah(callback)

    @router.callback_query(F.data == "sunnah:add")
    async def start_add(callback: CallbackQuery, state: FSMContext) -> None:
        await callback.answer()
        await state.set_state(SunnahForm.add_name)
        if callback.message:
            await callback.message.answer("Type a name for the new Sunnah activity.")

    @router.callback_query(F.data.startswith("sunnah:edit:"))
    async def start_edit(callback: CallbackQuery, state: FSMContext) -> None:
        if not callback.data:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        await callback.answer()
        await state.update_data(activity_id=activity_id)
        await state.set_state(SunnahForm.rename_name)
        if callback.message:
            await callback.message.answer("Type the new name for this activity.")

    @router.callback_query(F.data.startswith("sunnah:delete:"))
    async def delete_activity(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        deleted = await database.delete_sunnah_activity(callback.from_user.id, activity_id)
        await callback.answer("Activity deleted." if deleted else "Activity not found.")
        await render_sunnah(callback)

    @router.message(SunnahForm.add_name)
    async def save_new_activity(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            await state.clear()
            return
        await database.upsert_user(message.from_user.id)
        try:
            await database.add_sunnah_activity(message.from_user.id, message.text)
            await message.answer(f"Added: <b>{escape(message.text.strip())}</b>")
        except ValueError as error:
            await message.answer(str(error))
            await state.clear()
            return
        await state.clear()

    @router.message(SunnahForm.rename_name)
    async def save_renamed_activity(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            await state.clear()
            return
        data = await state.get_data()
        try:
            renamed = await database.rename_sunnah_activity(
                message.from_user.id, int(data["activity_id"]), message.text
            )
            if renamed:
                await message.answer(f"Renamed: <b>{escape(message.text.strip())}</b>")
            else:
                await message.answer("This activity could not be found.")
        except (KeyError, ValueError) as error:
            await message.answer(str(error))
        await state.clear()
