import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_path: Path
    log_level: str = "INFO"


def get_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is missing. Copy .env.example to .env and add your Telegram bot token.")

    database_path = Path(os.getenv("DATABASE_PATH", "data/tracker.db")).expanduser()
    if not database_path.is_absolute():
        database_path = Path(__file__).resolve().parent / database_path

    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        log_level = "INFO"

    return Settings(
        bot_token=token,
        database_path=database_path,
        log_level=log_level,
    )
