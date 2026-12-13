# Deployment Preparation

This project uses Telegram polling, so it needs one always-on process. Do not start multiple polling processes with the same bot token.

## Environment

Set these variables on the host:

- `BOT_TOKEN`: Telegram bot token from BotFather. Never commit this value.
- `DATABASE_PATH`: default is `data/tracker.db`.
- `LOG_LEVEL`: usually `INFO`.

Example host variables:

```text
BOT_TOKEN=<secret-token>
DATABASE_PATH=/app/data/tracker.db
LOG_LEVEL=INFO
```

## Docker

Build locally:

```powershell
docker build -t islamic-tracker-bot .
```

Run with a persistent database volume:

```powershell
docker run --name islamic-tracker-bot --restart unless-stopped `
  -e BOT_TOKEN=<secret-token> `
  -e DATABASE_PATH=/app/data/tracker.db `
  -v islamic-tracker-data:/app/data `
  islamic-tracker-bot
```

Do not include the real token in shell history if possible. Configure Docker secrets or host environment variables instead.

## Hosting options

Recommended simple choices:

1. VPS: most control and lowest recurring surprise from SQLite hosting limits.
2. Railway or Render: easy container deployment and persistent disk.
3. Windows server: run as an NSSM or Task Scheduler-managed process.

Do not deploy to an ephemeral filesystem unless database storage is mounted persistently.

## Backups

Create a consistent backup while SQLite is in use:

```powershell
C:\islamic-tracker-env\Scripts\python.exe scripts\backup_database.py --keep 30
```

The backup utility keeps the newest 30 copies by default in `backups/`.

Before restoring:

1. Stop the bot.
2. Copy a backup over the active database file.
3. Restart the bot.
4. Run the tests.

For Docker, back up the `islamic-tracker-data` volume using the host's backup system.

## Monitoring

Monitor:

- Container or process uptime
- Restart count
- Application logs
- Disk use for SQLite and backups
- Telegram API errors

Restart after configuration or code changes. APScheduler reminder jobs are rebuilt from SQLite whenever the application starts.

## Deployment status

No credentials were added and no deployment was performed. Deploy only after explicit approval and a real token are supplied.
