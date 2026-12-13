from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def sunnah_keyboard(activities: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for activity in activities:
        checkbox = "☑" if activity["completed"] else "☐"
        rows.append([
            InlineKeyboardButton(
                text=f'{checkbox} {activity["name"]}',
                callback_data=f'sunnah:toggle:{activity["id"]}',
            ),
            InlineKeyboardButton(text="Edit", callback_data=f'sunnah:edit:{activity["id"]}'),
            InlineKeyboardButton(text="Delete", callback_data=f'sunnah:delete:{activity["id"]}'),
        ])
    rows.append([InlineKeyboardButton(text="Add activity", callback_data="sunnah:add")])
    rows.append([InlineKeyboardButton(text="Back to menu", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
