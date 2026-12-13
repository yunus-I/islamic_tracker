# Islamic Personal Progress & Habit Tracker Bot

Phase 1 provides the project foundation, SQLite database setup, and main Telegram menu.

## Verified environment

The project was prepared for Python 3.12 or a compatible newer Python release. Python 3.14 is currently available in this workspace.

In PowerShell, use the version you installed:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
python main.py
```

If Windows blocks virtual-environment creation inside a OneDrive folder, temporarily run with:

```powershell
py -3.14 -m pip install -r requirements.txt
py -3.14 -m pytest -q
py -3.14 main.py
```

Keep PowerShell open while polling Telegram. Send `/start` or `/menu` to the bot.

## Recommended setup

Use Python 3.12 outside OneDrive:

```powershell
py -3.12 -m venv C:\islamic-tracker-env
C:\islamic-tracker-env\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
C:\islamic-tracker-env\Scripts\python.exe -m pytest -q
C:\islamic-tracker-env\Scripts\python.exe main.py
```

Add the real bot token only to `.env`. Never commit `.env`.

## Deployment

No deployment or credential setup is performed automatically. Read `DEPLOYMENT.md` for Docker, hosting, backup, monitoring, and restart guidance.
