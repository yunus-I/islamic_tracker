from bot.keyboards.main_menu import back_to_menu_keyboard, main_menu_keyboard
from bot.keyboards.fard import fard_keyboard
from bot.keyboards.sunnah import sunnah_keyboard
from bot.handlers.others import is_due
from bot.keyboards.others import recurrence_keyboard, weekday_keyboard
from bot.keyboards.settings import reminder_category_keyboard, settings_keyboard, timezone_keyboard
from bot.keyboards.progress import progress_keyboard
from bot.utils.progress import percent_change, period_bounds, progress_bar
from datetime import date


def test_main_menu_has_three_categories() -> None:
    keyboard = main_menu_keyboard()

    assert len(keyboard.inline_keyboard) == 5
    assert [row[0].text for row in keyboard.inline_keyboard] == ["Fard", "Sunnah", "Others", "Progress", "Settings"]
    assert [row[0].callback_data for row in keyboard.inline_keyboard] == [
        "category:fard",
        "category:sunnah",
        "category:others",
        "progress",
        "settings",
    ]


def test_back_to_menu_has_menu_button() -> None:
    keyboard = back_to_menu_keyboard()

    assert keyboard.inline_keyboard[0][0].text == "Back to menu"
    assert keyboard.inline_keyboard[0][0].callback_data == "menu"


def test_fard_keyboard_has_dynamic_checkboxes() -> None:
    status = {
        "Fajr": True,
        "Dhuhr": False,
        "Asr": True,
        "Maghrib": False,
        "Isha": False,
    }

    keyboard = fard_keyboard(status)
    prayer_rows = keyboard.inline_keyboard[:-1]

    assert [row[0].text for row in prayer_rows] == [
        "☑ Fajr",
        "☐ Dhuhr",
        "☑ Asr",
        "☐ Maghrib",
        "☐ Isha",
    ]
    assert keyboard.inline_keyboard[-1][0].callback_data == "menu"


def test_sunnah_keyboard_has_completion_and_crud_buttons() -> None:
    keyboard = sunnah_keyboard([
        {"id": 7, "name": "Morning reflection", "completed": 1},
        {"id": 8, "name": "Evening reading", "completed": 0},
    ])

    assert keyboard.inline_keyboard[0][0].text == "☑ Morning reflection"
    assert keyboard.inline_keyboard[0][0].callback_data == "sunnah:toggle:7"
    assert keyboard.inline_keyboard[0][1].callback_data == "sunnah:edit:7"
    assert keyboard.inline_keyboard[0][2].callback_data == "sunnah:delete:7"
    assert keyboard.inline_keyboard[2][0].callback_data == "sunnah:add"


def test_recurrence_helpers_support_all_types() -> None:
    assert is_due({"recurrence": "daily", "weekdays": "", "monthly_day": None, "yearly_month": None, "yearly_day": None}, "2026-12-13") is True
    assert is_due({"recurrence": "weekly", "weekdays": "6", "monthly_day": None, "yearly_month": None, "yearly_day": None}, "2026-12-13") is True
    assert is_due({"recurrence": "monthly", "weekdays": "", "monthly_day": 13, "yearly_month": None, "yearly_day": None}, "2026-12-13") is True
    assert is_due({"recurrence": "yearly", "weekdays": "", "monthly_day": None, "yearly_month": 12, "yearly_day": 13}, "2026-12-13") is True


def test_recurrence_and_weekday_keyboards() -> None:
    recurrence = recurrence_keyboard()
    assert [row[0].text for row in recurrence.inline_keyboard[:4]] == ["Daily", "Weekly", "Monthly", "Yearly"]

    weekdays = weekday_keyboard({0, 3})
    assert weekdays.inline_keyboard[0][0].text == "☑ Mon"
    assert weekdays.inline_keyboard[3][0].text == "☑ Thu"


def test_settings_and_timezone_keyboards() -> None:
    reminders = {
        "fard": {"enabled": True, "reminder_time": "06:30"},
        "sunnah": {"enabled": False, "reminder_time": "18:00"},
        "others": {"enabled": True, "reminder_time": "20:15"},
    }
    keyboard = settings_keyboard("Africa/Addis_Ababa", reminders)

    assert keyboard.inline_keyboard[0][0].callback_data == "settings:timezone"
    assert "Fard: On — 06:30" in keyboard.inline_keyboard[1][0].text

    category = reminder_category_keyboard("sunnah", reminders["sunnah"])
    assert category.inline_keyboard[0][0].text == "Enable"

    timezone = timezone_keyboard()
    assert timezone.inline_keyboard[0][0].callback_data == "settings:tzset:Africa/Addis_Ababa"


def test_progress_formatting_helpers() -> None:
    assert progress_bar(50) == "▰▰▰▰▰▱▱▱▱▱"
    assert percent_change(80, 60) == "20 percentage point(s) higher than the previous period"


def test_progress_period_bounds() -> None:
    today = date(2026, 12, 13)
    week_start, week_end, previous_start, previous_end = period_bounds(today, "week")
    assert week_start.isoformat() == "2026-12-07"
    assert week_end.isoformat() == "2026-12-13"
    assert previous_start.isoformat() == "2026-11-30"
    assert previous_end.isoformat() == "2026-12-06"


def test_progress_keyboard() -> None:
    keyboard = progress_keyboard()
    assert keyboard.inline_keyboard[0][0].callback_data == "progress:today"
    assert keyboard.inline_keyboard[-1][0].callback_data == "menu"
