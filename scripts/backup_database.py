import argparse
import sqlite3
from datetime import datetime
from pathlib import Path


def backup(database_path: Path, backup_directory: Path, keep: int) -> Path:
    if not database_path.exists():
        raise FileNotFoundError(f"Database not found: {database_path}")

    backup_directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    destination = backup_directory / f"tracker-{timestamp}.sqlite3"

    source = sqlite3.connect(database_path)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()

    backups = sorted(backup_directory.glob("tracker-*.sqlite3"), key=lambda path: path.stat().st_mtime, reverse=True)
    for old_backup in backups[keep:]:
        old_backup.unlink()

    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create a consistent SQLite backup")
    parser.add_argument("--database", default="data/tracker.db")
    parser.add_argument("--directory", default="backups")
    parser.add_argument("--keep", type=int, default=30)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    destination = backup(project_root / args.database, project_root / args.directory, args.keep)
    print(destination)
