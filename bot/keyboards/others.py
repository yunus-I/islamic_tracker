from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


WEEKDAYS = [("Mon", 0), ("Tue", 1), ("Wed", 2), ("Thu", 3), ("Fri", 4), ("Sat", 5), ("Sun", 6)]


def recurrence_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Daily", callback_data="others:recurrence:daily")],
        [InlineKeyboardButton(text="Weekly", callback_data="others:recurrence:weekly")],
        [InlineKeyboardButton(text="Monthly", callback_data="others:recurrence:monthly")],
        [InlineKeyboardButton(text="Yearly", callback_data="others:recurrence:yearly")],
        [InlineKeyboardButton(text="Cancel", callback_data="category:others")],
    ])


def weekday_keyboard(selected: set[int]) -> InlineKeyboardMarkup:
    rows = []
    for name, number in WEEKDAYS:
        marker = "☑" if number in selected else "☐"
        rows.append([InlineKeyboardButton(text=f"{marker} {name}", callback_data=f"others:weekday:{number}")])
    rows.append([InlineKeyboardButton(text="Done", callback_data="others:weekday_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def others_keyboard(activities: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for activity in activities:
        checkbox = "☑" if activity["completed"] else "☐"
        detail = activity.get("description", "")
        label = f"{checkbox} {activity['name']}"
        if detail:
            label += f" — {detail[:35]}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"others:toggle:{activity['id']}")])
        rows.append([
            InlineKeyboardButton(text="Edit", callback_data=f"others:edit:{activity['id']}"),
            InlineKeyboardButton(text="Delete", callback_data=f"others:delete:{activity['id']}"),
        ])
    rows.append([InlineKeyboardButton(text="Add activity", callback_data="others:add")])
    rows.append([InlineKeyboardButton(text="Back to menu", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
