# LovePing Match

A Python Telegram dating bot where users register profiles, discover matches globally (with priority for Nigeria, Mexico, USA, Peru & Ecuador), and chat with mutual matches directly in Telegram.

## Run & Operate

- `python main.py` — run the bot (workflow: "LovePing Match Bot")
- Required secret: `TELEGRAM_BOT_TOKEN` — from @BotFather on Telegram

## Stack

- Python 3.11
- python-telegram-bot 22 (async, polling)
- SQLAlchemy + SQLite (stored in `bot/data/loveping.db`)

## Where things live

- `bot/main.py` — app entry point, handlers registration
- `bot/commands.py` — all command and callback logic
- `bot/database.py` — SQLAlchemy models (User, Match, Message)
- `bot/helpers.py` — keyboards and profile text formatting
- `bot/states.py` — ConversationHandler states and constants
- `bot/data/loveping.db` — SQLite database (auto-created)

## Bot Commands

- `/start` — Welcome message, detects existing profile
- `/register` — Multi-step profile creation (name, age, gender, country, photo, bio)
- `/find` — Browse potential matches; priority countries shown first
- `/profile` — View your own profile with match count
- `/help` — Full command reference
- `/stopchat` — End an active chat relay session

## Architecture decisions

- SQLite for simplicity; easy to swap to Postgres via `DATABASE_URL` env var
- ConversationHandler for guided multi-step registration flow
- In-bot message relay: matched users chat via the bot without exposing phone numbers
- Priority countries (Nigeria, Mexico, USA, Peru, Ecuador) sorted to the top of /find results
- Mutual like detection: when both users like each other, both get a "It's a Match!" notification

## User preferences

_Populate as you build._

## Gotchas

- Bot uses polling mode; only one instance should run at a time
- Photos are stored as Telegram file_ids (not local files) — they remain accessible as long as the bot token is valid
