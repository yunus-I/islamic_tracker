from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database.database import Database
from bot.keyboards.others import others_keyboard, recurrence_keyboard, weekday_keyboard


router = Router()


class OthersForm(StatesGroup):
    name = State()
    description = State()
    monthly_day = State()
    yearly_date = State()


def local_today(timezone_name: str) -> str:
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Africa/Addis_Ababa")
    return datetime.now(timezone).date().isoformat()


def is_due(activity: dict, local_date: str) -> bool:
    date = datetime.strptime(local_date, "%Y-%m-%d").date()
    recurrence = activity["recurrence"]
    if recurrence == "daily":
        return True
    if recurrence == "weekly":
        selected = {int(value) for value in (activity["weekdays"] or "").split(",") if value}
        return date.weekday() in selected
    if recurrence == "monthly":
        return date.day == int(activity["monthly_day"] or 0)
    if recurrence == "yearly":
        return date.month == int(activity["yearly_month"] or 0) and date.day == int(activity["yearly_day"] or 0)
    return False


def register(database: Database) -> None:
    async def render_others(callback: CallbackQuery) -> None:
        if not callback.from_user or not callback.message:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        local_date = local_today(timezone_name)
        all_activities = await database.get_other_status(callback.from_user.id, local_date)
        activities = [item for item in all_activities if is_due(item, local_date)]
        completed = sum(bool(item["completed"]) for item in activities)
        total = len(activities)
        percent = round(completed * 100 / total) if total else 0
        await callback.message.edit_text(
            f"<b>Personal habits</b>\n\nDue today: {completed}/{total} completed ({percent}%)",
            reply_markup=others_keyboard(activities),
        )

    @router.callback_query(F.data == "category:others")
    async def show_others(callback: CallbackQuery) -> None:
        await callback.answer()
        await render_others(callback)

    @router.callback_query(F.data.startswith("others:toggle:"))
    async def toggle_activity(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        await database.toggle_other_activity(callback.from_user.id, activity_id, local_today(timezone_name))
        await callback.answer()
        await render_others(callback)

    @router.callback_query(F.data == "others:add")
    async def start_add(callback: CallbackQuery, state: FSMContext) -> None:
        await callback.answer()
        await state.clear()
        await state.set_state(OthersForm.name)
        if callback.message:
            await callback.message.answer("Type the name of the new personal activity.")

    @router.message(OthersForm.name)
    async def save_name(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        name = message.text.strip()
        if not name or len(name) > 100:
            await message.answer("Use a name between 1 and 100 characters.")
            return
        data = await state.get_data()
        if data.get("edit_activity_id") and message.from_user:
            await database.rename_other_activity(message.from_user.id, int(data["edit_activity_id"]), name)
        await state.update_data(name=name)
        await state.set_state(OthersForm.description)
        await message.answer("Type a target or description, or send '-' for none.")

    @router.message(OthersForm.description)
    async def save_description(message: Message, state: FSMContext) -> None:
        if not message.text:
            return
        description = "" if message.text.strip() == "-" else message.text.strip()
        await state.update_data(description=description)
        await message.answer("Choose how often this activity should appear:", reply_markup=recurrence_keyboard())

    @router.callback_query(F.data.startswith("others:recurrence:"))
    async def choose_recurrence(callback: CallbackQuery, state: FSMContext) -> None:
        if not callback.data:
            await callback.answer("Choose a valid recurrence.", show_alert=True)
            return
        recurrence = callback.data.rsplit(":", 1)[1]
        await state.update_data(recurrence=recurrence, weekdays=set(), monthly_day=None, yearly_month=None, yearly_day=None)
        await callback.answer()
        if recurrence == "weekly":
            await state.update_data(weekdays=set())
            if callback.message:
                await callback.message.edit_text("Select the weekdays:", reply_markup=weekday_keyboard(set()))
        elif recurrence == "monthly":
            await state.set_state(OthersForm.monthly_day)
            if callback.message:
                await callback.message.edit_text("Type the day of the month (1–31).")
        elif recurrence == "yearly":
            await state.set_state(OthersForm.yearly_date)
            if callback.message:
                await callback.message.edit_text("Type the yearly date as MM-DD, for example 04-23.")
        else:
            await create_activity(callback, state)

    @router.callback_query(F.data.startswith("others:weekday:"))
    async def choose_weekday(callback: CallbackQuery, state: FSMContext) -> None:
        if not callback.data:
            return
        number = int(callback.data.rsplit(":", 1)[1])
        data = await state.get_data()
        selected = set(data.get("weekdays", set()))
        if number in selected:
            selected.remove(number)
        else:
            selected.add(number)
        await state.update_data(weekdays=selected)
        await callback.answer()
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=weekday_keyboard(selected))

    @router.callback_query(F.data == "others:weekday_done")
    async def finish_weekdays(callback: CallbackQuery, state: FSMContext) -> None:
        data = await state.get_data()
        selected = set(data.get("weekdays", set()))
        if not selected:
            await callback.answer("Select at least one weekday.", show_alert=True)
            return
        await callback.answer()
        await create_activity(callback, state)

    @router.message(OthersForm.monthly_day)
    async def save_monthly(message: Message, state: FSMContext) -> None:
        try:
            day = int(message.text or "")
            if day < 1 or day > 31:
                raise ValueError
        except ValueError:
            await message.answer("Please enter a number from 1 to 31.")
            return
        await state.update_data(monthly_day=day)
        await create_activity_from_message(message, state)

    @router.message(OthersForm.yearly_date)
    async def save_yearly(message: Message, state: FSMContext) -> None:
        try:
            month_text, day_text = (message.text or "").split("-", 1)
            month, day = int(month_text), int(day_text)
            datetime(2024, month, day)
        except (ValueError, TypeError):
            await message.answer("Use MM-DD, for example 04-23.")
            return
        await state.update_data(yearly_month=month, yearly_day=day)
        await create_activity_from_message(message, state)

    async def create_activity_from_message(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        if not message.from_user:
            await state.clear()
            return
        await database.upsert_user(message.from_user.id)
        weekdays = ",".join(str(value) for value in sorted(data.get("weekdays", set())))
        try:
            if data.get("edit_activity_id"):
                await database.update_other_activity(
                    message.from_user.id,
                    int(data["edit_activity_id"]),
                    data["description"],
                    data["recurrence"],
                    weekdays,
                    data.get("monthly_day"),
                    data.get("yearly_month"),
                    data.get("yearly_day"),
                )
                await message.answer("Activity updated")
            else:
                await database.add_other_activity(
                    message.from_user.id,
                    data["name"],
                    data["description"],
                    data["recurrence"],
                    weekdays,
                    data.get("monthly_day"),
                    data.get("yearly_month"),
                    data.get("yearly_day"),
                )
                await message.answer("Activity added")
        except (KeyError, ValueError) as error:
            await message.answer(str(error))
        await state.clear()

    async def create_activity(callback: CallbackQuery, state: FSMContext) -> None:
        data = await state.get_data()
        if not callback.from_user:
            await state.clear()
            return
        await database.upsert_user(callback.from_user.id)
        weekdays = ",".join(str(value) for value in sorted(data.get("weekdays", set())))
        try:
            if data.get("edit_activity_id"):
                await database.update_other_activity(
                    callback.from_user.id,
                    int(data["edit_activity_id"]),
                    data["description"],
                    data["recurrence"],
                    weekdays,
                    data.get("monthly_day"),
                    data.get("yearly_month"),
                    data.get("yearly_day"),
                )
                await callback.answer("Activity updated")
            else:
                await database.add_other_activity(
                    callback.from_user.id,
                    data["name"],
                    data["description"],
                    data["recurrence"],
                    weekdays,
                    data.get("monthly_day"),
                    data.get("yearly_month"),
                    data.get("yearly_day"),
                )
                await callback.answer("Activity added")
        except (KeyError, ValueError) as error:
            await callback.answer(str(error), show_alert=True)
        await state.clear()

    @router.callback_query(F.data.startswith("others:delete:"))
    async def delete_activity(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        deleted = await database.delete_other_activity(callback.from_user.id, activity_id)
        await callback.answer("Activity deleted." if deleted else "Activity not found.")
        await render_others(callback)

    @router.callback_query(F.data.startswith("others:edit:"))
    async def edit_activity(callback: CallbackQuery, state: FSMContext) -> None:
        if not callback.data:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        activity_id = int(callback.data.rsplit(":", 1)[1])
        await state.clear()
        await state.update_data(edit_activity_id=activity_id)
        await state.set_state(OthersForm.name)
        await callback.answer()
        if callback.message:
            await callback.message.answer("Type the new name for this activity.")
