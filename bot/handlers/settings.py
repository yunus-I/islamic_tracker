from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database.database import Database
from bot.keyboards.settings import confirm_delete_keyboard, reminder_category_keyboard, settings_keyboard, timezone_keyboard
from bot.scheduler.reminders import ReminderScheduler


router = Router()


class SettingsForm(StatesGroup):
    reminder_time = State()
    timezone = State()


def valid_time(value: str) -> bool:
    try:
        hour, minute = (int(part) for part in value.strip().split(":"))
        return 0 <= hour <= 23 and 0 <= minute <= 59
    except (ValueError, AttributeError):
        return False


def register(database: Database, reminder_scheduler: ReminderScheduler) -> None:
    async def render_settings(callback: CallbackQuery) -> None:
        if not callback.from_user or not callback.message:
            await callback.answer("This action is unavailable.", show_alert=True)
            return
        user = await database.get_user(callback.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        reminders = await database.get_reminder_settings(callback.from_user.id)
        await callback.message.edit_text(
            "<b>Settings</b>",
            reply_markup=settings_keyboard(timezone_name, reminders),
        )

    @router.message(Command("settings"))
    async def settings_command(message: Message) -> None:
        if not message.from_user:
            return
        await database.upsert_user(message.from_user.id)
        user = await database.get_user(message.from_user.id)
        timezone_name = user["timezone"] if user else "Africa/Addis_Ababa"
        reminders = await database.get_reminder_settings(message.from_user.id)
        await message.answer("<b>Settings</b>", reply_markup=settings_keyboard(timezone_name, reminders))

    @router.callback_query(F.data == "settings")
    async def settings_callback(callback: CallbackQuery) -> None:
        await callback.answer()
        await render_settings(callback)

    @router.callback_query(F.data == "settings:timezone")
    async def timezone_menu(callback: CallbackQuery) -> None:
        await callback.answer()
        if callback.message:
            await callback.message.edit_text("Choose your timezone:", reply_markup=timezone_keyboard())

    @router.callback_query(F.data.startswith("settings:tzset:"))
    async def set_timezone(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            return
        timezone_name = callback.data.split(":", 2)[2]
        try:
            ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            await callback.answer("Invalid timezone.", show_alert=True)
            return
        await database.set_timezone(callback.from_user.id, timezone_name)
        await callback.answer("Timezone updated")
        await reminder_scheduler.rebuild()
        await render_settings(callback)

    @router.callback_query(F.data == "settings:tzcustom")
    async def custom_timezone(callback: CallbackQuery, state: FSMContext) -> None:
        await callback.answer()
        await state.set_state(SettingsForm.timezone)
        if callback.message:
            await callback.message.edit_text("Type a timezone name, for example Europe/London.")

    @router.message(SettingsForm.timezone)
    async def save_custom_timezone(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            await state.clear()
            return
        timezone_name = message.text.strip()
        try:
            ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError):
            await message.answer("That timezone is not valid. Try Europe/London or Africa/Addis_Ababa.")
            return
        await database.set_timezone(message.from_user.id, timezone_name)
        await reminder_scheduler.rebuild()
        await state.clear()
        await message.answer(f"Timezone updated to <b>{timezone_name}</b>")

    @router.callback_query(F.data.startswith("settings:category:"))
    async def category_settings(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            return
        category = callback.data.rsplit(":", 1)[1]
        reminders = await database.get_reminder_settings(callback.from_user.id)
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(
                f"<b>{category.title()} reminders</b>",
                reply_markup=reminder_category_keyboard(category, reminders[category]),
            )

    @router.callback_query(F.data.startswith("settings:toggle:"))
    async def toggle_reminder(callback: CallbackQuery) -> None:
        if not callback.data or not callback.from_user:
            return
        category = callback.data.rsplit(":", 1)[1]
        setting = await database.toggle_reminder(callback.from_user.id, category)
        await reminder_scheduler.rebuild()
        await callback.answer("Reminder enabled" if setting["enabled"] else "Reminder disabled")
        if callback.message:
            await callback.message.edit_text(
                f"<b>{category.title()} reminders</b>",
                reply_markup=reminder_category_keyboard(category, setting),
            )

    @router.callback_query(F.data.startswith("settings:time:"))
    async def ask_time(callback: CallbackQuery, state: FSMContext) -> None:
        if not callback.data:
            return
        category = callback.data.rsplit(":", 1)[1]
        await state.update_data(category=category)
        await state.set_state(SettingsForm.reminder_time)
        await callback.answer()
        if callback.message:
            await callback.message.edit_text("Type a 24-hour time, for example 06:30.")

    @router.message(SettingsForm.reminder_time)
    async def save_time(message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            await state.clear()
            return
        value = message.text.strip()
        if not valid_time(value):
            await message.answer("Use 24-hour format with two digits, such as 06:30 or 18:00.")
            return
        hour, minute = (int(part) for part in value.split(":"))
        normalized = f"{hour:02d}:{minute:02d}"
        data = await state.get_data()
        category = data["category"]
        reminders = await database.get_reminder_settings(message.from_user.id)
        await database.set_reminder(message.from_user.id, category, reminders[category]["enabled"], normalized)
        await reminder_scheduler.rebuild()
        await state.clear()
        await message.answer(f"<b>{category.title()}</b> reminder time updated to <b>{normalized}</b>")

    @router.callback_query(F.data == "settings:data_delete_confirm")
    async def confirm_delete(callback: CallbackQuery) -> None:
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(
                "This will delete all of your saved progress and settings. Continue?",
                reply_markup=confirm_delete_keyboard(),
            )

    @router.callback_query(F.data == "settings:data_delete")
    async def delete_data(callback: CallbackQuery) -> None:
        if not callback.from_user:
            return
        deleted = await database.delete_user_data(callback.from_user.id)
        await reminder_scheduler.rebuild()
        await callback.answer("Your personal data was deleted." if deleted else "No personal data was found.")
        if callback.message:
            await callback.message.edit_text(
                "Your personal data has been deleted. Send /start to begin again.",
                reply_markup=None,
            )
