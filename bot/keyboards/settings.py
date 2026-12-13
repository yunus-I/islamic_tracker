from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


COMMON_TIMEZONES = [
    "Africa/Addis_Ababa",
    "Africa/Cairo",
    "Africa/Johannesburg",
    "Europe/London",
    "Europe/Paris",
    "America/New_York",
    "Asia/Dubai",
    "Asia/Kolkata",
]


def settings_keyboard(timezone_name: str, reminders: dict) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"Timezone: {timezone_name}", callback_data="settings:timezone")]]
    for category in ("fard", "sunnah", "others"):
        setting = reminders[category]
        status = "On" if setting["enabled"] else "Off"
        label = f"{category.title()}: {status} — {setting['reminder_time']}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"settings:category:{category}")])
    rows.append([InlineKeyboardButton(text="Delete my personal data", callback_data="settings:data_delete_confirm")])
    rows.append([InlineKeyboardButton(text="Back to menu", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reminder_category_keyboard(category: str, setting: dict) -> InlineKeyboardMarkup:
    status = "Disable" if setting["enabled"] else "Enable"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=status, callback_data=f"settings:toggle:{category}")],
        [InlineKeyboardButton(text="Change time", callback_data=f"settings:time:{category}")],
        [InlineKeyboardButton(text="Back", callback_data="settings")],
    ])


def timezone_keyboard() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=name, callback_data=f"settings:tzset:{name}")] for name in COMMON_TIMEZONES]
    rows.append([InlineKeyboardButton(text="Type another timezone", callback_data="settings:tzcustom")])
    rows.append([InlineKeyboardButton(text="Back", callback_data="settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_delete_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Yes, delete all my data", callback_data="settings:data_delete")],
        [InlineKeyboardButton(text="Cancel", callback_data="settings")],
    ])
