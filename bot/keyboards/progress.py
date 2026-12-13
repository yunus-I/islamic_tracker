from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def progress_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Today", callback_data="progress:today")],
        [InlineKeyboardButton(text="Yesterday", callback_data="progress:yesterday")],
        [InlineKeyboardButton(text="This week", callback_data="progress:week")],
        [InlineKeyboardButton(text="This month", callback_data="progress:month")],
        [InlineKeyboardButton(text="This year", callback_data="progress:year")],
        [InlineKeyboardButton(text="Back to menu", callback_data="menu")],
    ])
