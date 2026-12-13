from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Fard", callback_data="category:fard")],
            [InlineKeyboardButton(text="Sunnah", callback_data="category:sunnah")],
            [InlineKeyboardButton(text="Others", callback_data="category:others")],
            [InlineKeyboardButton(text="Progress", callback_data="progress")],
            [InlineKeyboardButton(text="Settings", callback_data="settings")],
        ]
    )


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Back to menu", callback_data="menu")]
        ]
    )
