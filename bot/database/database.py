from pathlib import Path

import aiosqlite


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    async def connect(self) -> aiosqlite.Connection:
        return await aiosqlite.connect(self.path)

    async def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    timezone TEXT NOT NULL DEFAULT 'Africa/Addis_Ababa',
                    language_code TEXT NOT NULL DEFAULT 'en',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS fard_completions (
                    telegram_id INTEGER NOT NULL,
                    prayer TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (telegram_id, prayer, local_date),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE,
                    CHECK (prayer IN ('Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha'))
                )
                """
            )
            await connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_fard_user_date ON fard_completions (telegram_id, local_date)"
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sunnah_activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sunnah_completions (
                    telegram_id INTEGER NOT NULL,
                    activity_id INTEGER NOT NULL,
                    local_date TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (telegram_id, activity_id, local_date),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE,
                    FOREIGN KEY (activity_id) REFERENCES sunnah_activities (id) ON DELETE CASCADE
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS other_activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    recurrence TEXT NOT NULL CHECK (recurrence IN ('daily', 'weekly', 'monthly', 'yearly')),
                    weekdays TEXT NOT NULL DEFAULT '',
                    monthly_day INTEGER,
                    yearly_month INTEGER,
                    yearly_day INTEGER,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS other_completions (
                    telegram_id INTEGER NOT NULL,
                    activity_id INTEGER NOT NULL,
                    local_date TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (telegram_id, activity_id, local_date),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE,
                    FOREIGN KEY (activity_id) REFERENCES other_activities (id) ON DELETE CASCADE
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reminder_settings (
                    telegram_id INTEGER NOT NULL,
                    category TEXT NOT NULL CHECK (category IN ('fard', 'sunnah', 'others')),
                    enabled INTEGER NOT NULL DEFAULT 0,
                    reminder_time TEXT NOT NULL DEFAULT '18:00',
                    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (telegram_id, category),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE
                )
                """
            )
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reminder_deliveries (
                    telegram_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    delivered_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (telegram_id, category, local_date),
                    FOREIGN KEY (telegram_id) REFERENCES users (telegram_id) ON DELETE CASCADE
                )
                """
            )
            await connection.commit()
        finally:
            await connection.close()

    async def upsert_user(self, telegram_id: int) -> None:
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            await connection.execute(
                """
                INSERT INTO users (telegram_id)
                VALUES (?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    updated_at = datetime('now')
                """,
                (telegram_id,),
            )
            await connection.commit()
        finally:
            await connection.close()

    async def get_user(self, telegram_id: int) -> dict | None:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT telegram_id, timezone, language_code, created_at, updated_at "
                "FROM users WHERE telegram_id = ?",
                (telegram_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
            return dict(row) if row else None
        finally:
            await connection.close()

    async def get_fard_status(self, telegram_id: int, local_date: str) -> dict[str, bool]:
        prayers = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "SELECT prayer FROM fard_completions "
                "WHERE telegram_id = ? AND local_date = ?",
                (telegram_id, local_date),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            completed = {row[0] for row in rows}
            return {prayer: prayer in completed for prayer in prayers}
        finally:
            await connection.close()

    async def toggle_fard(self, telegram_id: int, prayer: str, local_date: str) -> bool:
        if prayer not in {"Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"}:
            raise ValueError("Unknown prayer")

        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "SELECT 1 FROM fard_completions "
                "WHERE telegram_id = ? AND prayer = ? AND local_date = ?",
                (telegram_id, prayer, local_date),
            )
            exists = await cursor.fetchone()
            await cursor.close()

            if exists:
                await connection.execute(
                    "DELETE FROM fard_completions "
                    "WHERE telegram_id = ? AND prayer = ? AND local_date = ?",
                    (telegram_id, prayer, local_date),
                )
                completed = False
            else:
                await connection.execute(
                    "INSERT INTO fard_completions (telegram_id, prayer, local_date) "
                    "VALUES (?, ?, ?)",
                    (telegram_id, prayer, local_date),
                )
                completed = True

            await connection.commit()
            return completed
        finally:
            await connection.close()

    async def add_sunnah_activity(self, telegram_id: int, name: str) -> int:
        name = name.strip()
        if not name:
            raise ValueError("Activity name cannot be empty")
        if len(name) > 100:
            raise ValueError("Activity name is too long")
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "INSERT INTO sunnah_activities (telegram_id, name) VALUES (?, ?)",
                (telegram_id, name),
            )
            await connection.commit()
            return cursor.lastrowid
        finally:
            await connection.close()

    async def rename_sunnah_activity(self, telegram_id: int, activity_id: int, name: str) -> bool:
        name = name.strip()
        if not name or len(name) > 100:
            raise ValueError("Activity name must be 1–100 characters")
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE sunnah_activities SET name = ?, updated_at = datetime('now') "
                "WHERE id = ? AND telegram_id = ?",
                (name, activity_id, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def delete_sunnah_activity(self, telegram_id: int, activity_id: int) -> bool:
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE sunnah_activities SET is_active = 0, updated_at = datetime('now') "
                "WHERE id = ? AND telegram_id = ?",
                (activity_id, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def get_sunnah_activities(self, telegram_id: int) -> list[dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT id, name FROM sunnah_activities "
                "WHERE telegram_id = ? AND is_active = 1 ORDER BY id",
                (telegram_id,),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            return [dict(row) for row in rows]
        finally:
            await connection.close()

    async def toggle_sunnah_activity(self, telegram_id: int, activity_id: int, local_date: str) -> bool:
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "SELECT 1 FROM sunnah_activities "
                "WHERE id = ? AND telegram_id = ? AND is_active = 1",
                (activity_id, telegram_id),
            )
            if await cursor.fetchone() is None:
                await cursor.close()
                return False
            await cursor.close()

            cursor = await connection.execute(
                "SELECT 1 FROM sunnah_completions "
                "WHERE telegram_id = ? AND activity_id = ? AND local_date = ?",
                (telegram_id, activity_id, local_date),
            )
            exists = await cursor.fetchone()
            await cursor.close()

            if exists:
                await connection.execute(
                    "DELETE FROM sunnah_completions "
                    "WHERE telegram_id = ? AND activity_id = ? AND local_date = ?",
                    (telegram_id, activity_id, local_date),
                )
                completed = False
            else:
                await connection.execute(
                    "INSERT INTO sunnah_completions (telegram_id, activity_id, local_date) "
                    "VALUES (?, ?, ?)",
                    (telegram_id, activity_id, local_date),
                )
                completed = True

            await connection.commit()
            return completed
        finally:
            await connection.close()

    async def get_sunnah_status(self, telegram_id: int, local_date: str) -> list[dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT a.id, a.name, EXISTS("
                "SELECT 1 FROM sunnah_completions c "
                "WHERE c.telegram_id = a.telegram_id AND c.activity_id = a.id AND c.local_date = ?"
                ") AS completed "
                "FROM sunnah_activities a "
                "WHERE a.telegram_id = ? AND a.is_active = 1 ORDER BY a.id",
                (local_date, telegram_id),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            return [dict(row) for row in rows]
        finally:
            await connection.close()

    async def add_other_activity(self, telegram_id: int, name: str, description: str, recurrence: str, weekdays: str, monthly_day: int | None, yearly_month: int | None, yearly_day: int | None) -> int:
        name = name.strip()
        if not name:
            raise ValueError("Activity name cannot be empty")
        if len(name) > 100:
            raise ValueError("Activity name is too long")
        if recurrence not in ('daily', 'weekly', 'monthly', 'yearly'):
            raise ValueError("Invalid recurrence type")
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                """
                INSERT INTO other_activities (telegram_id, name, description, recurrence, weekdays, monthly_day, yearly_month, yearly_day)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (telegram_id, name, description, recurrence, weekdays, monthly_day, yearly_month, yearly_day),
            )
            await connection.commit()
            return cursor.lastrowid
        finally:
            await connection.close()

    async def rename_other_activity(self, telegram_id: int, activity_id: int, name: str) -> bool:
        name = name.strip()
        if not name or len(name) > 100:
            raise ValueError("Activity name must be 1–100 characters")
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE other_activities SET name = ?, updated_at = datetime('now') "
                "WHERE id = ? AND telegram_id = ?",
                (name, activity_id, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def delete_other_activity(self, telegram_id: int, activity_id: int) -> bool:
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE other_activities SET is_active = 0, updated_at = datetime('now') "
                "WHERE id = ? AND telegram_id = ?",
                (activity_id, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def get_other_activities(self, telegram_id: int) -> list[dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT id, name, description, recurrence, weekdays, monthly_day, yearly_month, yearly_day FROM other_activities "
                "WHERE telegram_id = ? AND is_active = 1 ORDER BY id",
                (telegram_id,),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            return [dict(row) for row in rows]
        finally:
            await connection.close()

    async def toggle_other_activity(self, telegram_id: int, activity_id: int, local_date: str) -> bool:
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "SELECT 1 FROM other_activities "
                "WHERE id = ? AND telegram_id = ? AND is_active = 1",
                (activity_id, telegram_id),
            )
            if await cursor.fetchone() is None:
                await cursor.close()
                return False
            await cursor.close()

            cursor = await connection.execute(
                "SELECT 1 FROM other_completions "
                "WHERE telegram_id = ? AND activity_id = ? AND local_date = ?",
                (telegram_id, activity_id, local_date),
            )
            exists = await cursor.fetchone()
            await cursor.close()

            if exists:
                await connection.execute(
                    "DELETE FROM other_completions "
                    "WHERE telegram_id = ? AND activity_id = ? AND local_date = ?",
                    (telegram_id, activity_id, local_date),
                )
                completed = False
            else:
                await connection.execute(
                    "INSERT INTO other_completions (telegram_id, activity_id, local_date) "
                    "VALUES (?, ?, ?)",
                    (telegram_id, activity_id, local_date),
                )
                completed = True

            await connection.commit()
            return completed
        finally:
            await connection.close()

    async def get_other_status(self, telegram_id: int, local_date: str) -> list[dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT a.id, a.name, a.description, a.recurrence, a.weekdays, a.monthly_day, a.yearly_month, a.yearly_day, EXISTS("
                "SELECT 1 FROM other_completions c "
                "WHERE c.telegram_id = a.telegram_id AND c.activity_id = a.id AND c.local_date = ?"
                ") AS completed "
                "FROM other_activities a "
                "WHERE a.telegram_id = ? AND a.is_active = 1 ORDER BY a.id",
                (local_date, telegram_id),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            return [dict(row) for row in rows]
        finally:
            await connection.close()

    async def update_other_activity(self, telegram_id: int, activity_id: int, description: str = "", recurrence: str = "daily", weekdays: str = "", monthly_day: int | None = None, yearly_month: int | None = None, yearly_day: int | None = None) -> bool:
        if recurrence not in {"daily", "weekly", "monthly", "yearly"}:
            raise ValueError("Invalid recurrence type")
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE other_activities SET description = ?, recurrence = ?, weekdays = ?, monthly_day = ?, yearly_month = ?, yearly_day = ?, updated_at = datetime('now') "
                "WHERE id = ? AND telegram_id = ?",
                (description[:500], recurrence, weekdays, monthly_day, yearly_month, yearly_day, activity_id, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def set_timezone(self, telegram_id: int, timezone_name: str) -> bool:
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "UPDATE users SET timezone = ?, updated_at = datetime('now') WHERE telegram_id = ?",
                (timezone_name, telegram_id),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def set_reminder(self, telegram_id: int, category: str, enabled: bool, reminder_time: str) -> None:
        if category not in {"fard", "sunnah", "others"}:
            raise ValueError("Unknown reminder category")
        connection = await self.connect()
        try:
            await connection.execute(
                """
                INSERT INTO reminder_settings (telegram_id, category, enabled, reminder_time)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(telegram_id, category) DO UPDATE SET
                    enabled = excluded.enabled,
                    reminder_time = excluded.reminder_time,
                    updated_at = datetime('now')
                """,
                (telegram_id, category, int(enabled), reminder_time),
            )
            await connection.commit()
        finally:
            await connection.close()

    async def toggle_reminder(self, telegram_id: int, category: str) -> dict:
        if category not in {"fard", "sunnah", "others"}:
            raise ValueError("Unknown reminder category")
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT enabled, reminder_time FROM reminder_settings "
                "WHERE telegram_id = ? AND category = ?",
                (telegram_id, category),
            )
            row = await cursor.fetchone()
            await cursor.close()
            enabled = 0 if row and row["enabled"] else 1
            reminder_time = row["reminder_time"] if row else "18:00"
            await connection.execute(
                """
                INSERT INTO reminder_settings (telegram_id, category, enabled, reminder_time)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(telegram_id, category) DO UPDATE SET
                    enabled = excluded.enabled,
                    updated_at = datetime('now')
                """,
                (telegram_id, category, enabled, reminder_time),
            )
            await connection.commit()
            return {"enabled": bool(enabled), "reminder_time": reminder_time}
        finally:
            await connection.close()

    async def get_reminder_settings(self, telegram_id: int) -> dict[str, dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT category, enabled, reminder_time FROM reminder_settings WHERE telegram_id = ?",
                (telegram_id,),
            )
            rows = await cursor.fetchall()
            await cursor.close()
            result = {category: {"enabled": False, "reminder_time": "18:00"} for category in ("fard", "sunnah", "others")}
            for row in rows:
                result[row["category"]] = {"enabled": bool(row["enabled"]), "reminder_time": row["reminder_time"]}
            return result
        finally:
            await connection.close()

    async def get_all_enabled_reminders(self) -> list[dict]:
        connection = await self.connect()
        try:
            connection.row_factory = aiosqlite.Row
            cursor = await connection.execute(
                "SELECT r.telegram_id, r.category, r.reminder_time, u.timezone "
                "FROM reminder_settings r JOIN users u ON u.telegram_id = r.telegram_id "
                "WHERE r.enabled = 1"
            )
            rows = await cursor.fetchall()
            await cursor.close()
            return [dict(row) for row in rows]
        finally:
            await connection.close()

    async def claim_reminder_delivery(self, telegram_id: int, category: str, local_date: str) -> bool:
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "INSERT OR IGNORE INTO reminder_deliveries (telegram_id, category, local_date) VALUES (?, ?, ?)",
                (telegram_id, category, local_date),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()

    async def get_progress_summary(self, telegram_id: int, start_date: str, end_date: str) -> dict:
        connection = await self.connect()
        try:
            cursor = await connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT local_date) FROM fard_completions "
                "WHERE telegram_id = ? AND local_date >= ? AND local_date <= ?",
                (telegram_id, start_date, end_date),
            )
            fard_row = await cursor.fetchone()
            await cursor.close()

            cursor = await connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT local_date) FROM sunnah_completions "
                "WHERE telegram_id = ? AND local_date >= ? AND local_date <= ?",
                (telegram_id, start_date, end_date),
            )
            sunnah_row = await cursor.fetchone()
            await cursor.close()

            cursor = await connection.execute(
                "SELECT COUNT(*) FROM sunnah_activities WHERE telegram_id = ? AND is_active = 1",
                (telegram_id,),
            )
            active_sunnah_row = await cursor.fetchone()
            await cursor.close()

            cursor = await connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT local_date) FROM other_completions "
                "WHERE telegram_id = ? AND local_date >= ? AND local_date <= ?",
                (telegram_id, start_date, end_date),
            )
            others_row = await cursor.fetchone()
            await cursor.close()

            return {
                "fard_completed": int(fard_row[0] or 0),
                "fard_tracked_days": int(fard_row[1] or 0),
                "sunnah_completed": int(sunnah_row[0] or 0),
                "sunnah_tracked_days": int(sunnah_row[1] or 0),
                "active_sunnah": int(active_sunnah_row[0] or 0),
                "others_completed": int(others_row[0] or 0),
                "others_tracked_days": int(others_row[1] or 0),
            }
        finally:
            await connection.close()

    async def delete_user_data(self, telegram_id: int) -> bool:
        connection = await self.connect()
        try:
            await connection.execute("PRAGMA foreign_keys = ON")
            cursor = await connection.execute(
                "DELETE FROM users WHERE telegram_id = ?",
                (telegram_id,),
            )
            await connection.commit()
            return cursor.rowcount > 0
        finally:
            await connection.close()
