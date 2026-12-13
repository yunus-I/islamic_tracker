from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.database.database import Database
from bot.keyboards.main_menu import back_to_menu_keyboard, main_menu_keyboard


router = Router()


def register(database: Database) -> None:
    @router.message(Command("start", "menu"))
    async def show_menu(message: Message) -> None:
        if message.from_user:
            await database.upsert_user(message.from_user.id)

        first_name = message.from_user.first_name if message.from_user else ""
        greeting = f", {first_name}" if first_name else ""
        await message.answer(
            f"Welcome{greeting}! Choose a category to continue.",
            reply_markup=main_menu_keyboard(),
        )

    @router.callback_query(F.data == "menu")
    async def edit_to_menu(callback: CallbackQuery) -> None:
        if callback.from_user:
            await database.upsert_user(callback.from_user.id)
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(
                "Choose a category:",
                reply_markup=main_menu_keyboard(),
            )

    @router.message(Command("help"))
    async def help_command(message: Message) -> None:
        await message.answer(
            "<b>Available commands</b>\n"
            "/start or /menu - open the main menu\n"
            "/settings - reminder and timezone settings\n"
            "/progress - view completion progress\n"
            "/help - show this guide"
        )
