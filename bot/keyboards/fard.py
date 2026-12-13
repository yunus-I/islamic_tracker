from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


PRAYERS = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")


def fard_keyboard(status: dict[str, bool]) -> InlineKeyboardMarkup:
    rows = []
    for prayer in PRAYERS:
        checkbox = "☑" if status.get(prayer, False) else "☐"
        rows.append([
            InlineKeyboardButton(
                text=f"{checkbox} {prayer}",
                callback_data=f"fard:toggle:{prayer.lower()}",
            )
        ])
    rows.append([InlineKeyboardButton(text="Back to menu", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
