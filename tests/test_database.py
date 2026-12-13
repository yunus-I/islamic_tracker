from pathlib import Path

import pytest

from bot.database.database import Database


@pytest.mark.asyncio
async def test_database_initializes_and_saves_user(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(123456789)

    user = await database.get_user(123456789)

    assert user is not None
    assert user["telegram_id"] == 123456789
    assert user["timezone"] == "Africa/Addis_Ababa"
    assert user["language_code"] == "en"


@pytest.mark.asyncio
async def test_upsert_does_not_duplicate_user(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()

    await database.upsert_user(42)
    await database.upsert_user(42)

    connection = await database.connect()
    try:
        cursor = await connection.execute("SELECT COUNT(*) FROM users")
        row = await cursor.fetchone()
        await cursor.close()
    finally:
        await connection.close()

    assert row is not None
    assert row[0] == 1


@pytest.mark.asyncio
async def test_fard_toggle_and_undo(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(100)

    assert await database.toggle_fard(100, "Fajr", "2026-12-13") is True
    status = await database.get_fard_status(100, "2026-12-13")
    assert status["Fajr"] is True

    assert await database.toggle_fard(100, "Fajr", "2026-12-13") is False
    status = await database.get_fard_status(100, "2026-12-13")
    assert status["Fajr"] is False


@pytest.mark.asyncio
async def test_fard_history_isolated_by_date_and_user(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(100)
    await database.upsert_user(200)

    await database.toggle_fard(100, "Dhuhr", "2026-12-12")
    await database.toggle_fard(100, "Asr", "2026-12-13")
    await database.toggle_fard(200, "Isha", "2026-12-13")

    previous_day = await database.get_fard_status(100, "2026-12-12")
    today = await database.get_fard_status(100, "2026-12-13")
    other_user = await database.get_fard_status(200, "2026-12-13")

    assert sum(previous_day.values()) == 1
    assert sum(today.values()) == 1
    assert previous_day["Dhuhr"] is True
    assert today["Asr"] is True
    assert other_user["Isha"] is True
    assert other_user["Asr"] is False


@pytest.mark.asyncio
async def test_sunnah_crud_and_completion(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(300)

    activity_id = await database.add_sunnah_activity(300, "Morning study")
    assert await database.rename_sunnah_activity(300, activity_id, "Daily reflection") is True

    assert await database.toggle_sunnah_activity(300, activity_id, "2026-12-13") is True
    status = await database.get_sunnah_status(300, "2026-12-13")
    assert status == [{"id": activity_id, "name": "Daily reflection", "completed": 1}]

    assert await database.toggle_sunnah_activity(300, activity_id, "2026-12-13") is False
    status = await database.get_sunnah_status(300, "2026-12-13")
    assert status[0]["completed"] == 0


@pytest.mark.asyncio
async def test_sunnah_delete_preserves_history_and_isolates_users(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(300)
    await database.upsert_user(400)

    activity_id = await database.add_sunnah_activity(300, "Charity")
    other_id = await database.add_sunnah_activity(400, "Private activity")
    await database.toggle_sunnah_activity(300, activity_id, "2026-12-12")

    assert await database.delete_sunnah_activity(300, activity_id) is True
    assert await database.get_sunnah_status(300, "2026-12-12") == []
    assert await database.rename_sunnah_activity(400, activity_id, "Wrong user") is False

    connection = await database.connect()
    try:
        cursor = await connection.execute(
            "SELECT COUNT(*) FROM sunnah_completions WHERE telegram_id = ?",
            (300,),
        )
        count = await cursor.fetchone()
        await cursor.close()
    finally:
        await connection.close()

    assert count is not None and count[0] == 1
    assert await database.delete_sunnah_activity(300, other_id) is False


@pytest.mark.asyncio
async def test_other_activity_recurrence_and_completion(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(500)

    daily_id = await database.add_other_activity(500, "Exercise", "30 minutes", "daily", "", None, None, None)
    weekly_id = await database.add_other_activity(500, "Study", "Two hours", "weekly", "0,3", None, None, None)
    monthly_id = await database.add_other_activity(500, "Review", "Once", "monthly", "", 15, None, None)
    yearly_id = await database.add_other_activity(500, "Annual lesson", "One time", "yearly", "", None, 4, 23)

    assert daily_id > 0
    assert weekly_id != monthly_id
    assert await database.toggle_other_activity(500, monthly_id, "2026-12-15") is True
    status = await database.get_other_status(500, "2026-12-15")
    monthly = next(item for item in status if item["id"] == monthly_id)
    assert monthly["completed"] == 1

    assert await database.delete_other_activity(500, yearly_id) is True
    assert await database.rename_other_activity(500, daily_id, "Walk") is True


@pytest.mark.asyncio
async def test_timezone_and_reminder_settings(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(600)

    assert await database.set_timezone(600, "Europe/London") is True
    await database.set_reminder(600, "fard", True, "06:30")

    settings = await database.get_reminder_settings(600)
    assert settings["fard"] == {"enabled": True, "reminder_time": "06:30"}
    assert settings["sunnah"]["enabled"] is False

    restored = await database.get_all_enabled_reminders()
    assert len(restored) == 1
    assert restored[0]["telegram_id"] == 600
    assert restored[0]["timezone"] == "Europe/London"


@pytest.mark.asyncio
async def test_duplicate_reminder_delivery(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(600)

    assert await database.claim_reminder_delivery(600, "sunnah", "2026-12-13") is True
    assert await database.claim_reminder_delivery(600, "sunnah", "2026-12-13") is False


@pytest.mark.asyncio
async def test_progress_summary_uses_recorded_history(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(700)

    await database.toggle_fard(700, "Fajr", "2026-12-12")
    await database.toggle_fard(700, "Dhuhr", "2026-12-12")
    await database.toggle_fard(700, "Fajr", "2026-12-13")

    yesterday = await database.get_progress_summary(700, "2026-12-12", "2026-12-12")
    today = await database.get_progress_summary(700, "2026-12-13", "2026-12-13")

    assert yesterday["fard_completed"] == 2
    assert yesterday["fard_tracked_days"] == 1
    assert today["fard_completed"] == 1
    assert today["fard_tracked_days"] == 1


@pytest.mark.asyncio
async def test_delete_user_data_removes_all_owned_records(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    await database.initialize()
    await database.upsert_user(800)
    await database.upsert_user(801)

    await database.toggle_fard(800, "Fajr", "2026-12-13")
    await database.set_reminder(800, "fard", True, "06:30")
    activity_id = await database.add_sunnah_activity(800, "Private")
    await database.toggle_sunnah_activity(800, activity_id, "2026-12-13")

    assert await database.delete_user_data(800) is True
    assert await database.get_user(800) is None
    assert await database.get_fard_status(800, "2026-12-13") == {
        "Fajr": False,
        "Dhuhr": False,
        "Asr": False,
        "Maghrib": False,
        "Isha": False,
    }
    assert await database.get_sunnah_status(800, "2026-12-13") == []
    assert await database.get_reminder_settings(800) == {
        "fard": {"enabled": False, "reminder_time": "18:00"},
        "sunnah": {"enabled": False, "reminder_time": "18:00"},
        "others": {"enabled": False, "reminder_time": "18:00"},
    }
    assert await database.get_user(801) is not None
