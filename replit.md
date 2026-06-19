# LovePing Match

A Python Telegram dating bot where users register profiles, discover matches globally, chat with mutual matches, and send message requests to anyone — directly in Telegram.

## Run & Operate

- `python main.py` — run the bot (workflow: "LovePing Match Bot")
- Required secret: `TELEGRAM_BOT_TOKEN` — from @BotFather on Telegram
- Optional secret: `ADMIN_PASSWORD` — for the /admin command
- Optional secret (future): `PAYSTACK_SECRET_KEY` — for premium payment integration

## Stack

- Python 3.11
- python-telegram-bot 22 (async, polling)
- SQLAlchemy + SQLite (stored in `bot/data/loveping.db`)
- deep-translator + langdetect (auto-translation)

## Where things live

- `bot/main.py` — app entry point, all handler registration
- `bot/commands.py` — all core command and callback logic
- `bot/editprofile.py` — /editprofile ConversationHandler
- `bot/msgrequest.py` — message request (send/accept/decline) logic
- `bot/translate.py` — auto-translation utilities (detect + translate)
- `bot/premium.py` — founder/premium checks, local currency display
- `bot/database.py` — SQLAlchemy models (User, Match, Message, MessageRequest, Report)
- `bot/helpers.py` — keyboards and profile text formatting
- `bot/states.py` — ConversationHandler states, FOUNDER_TELEGRAM_ID, PLANS, CURRENCY_MAP
- `bot/admin.py` — password-protected /admin panel
- `bot/data/loveping.db` — SQLite database (auto-created)

## Bot Commands

- `/start` — Welcome message, detects existing profile
- `/register` — Multi-step profile creation (name, age, gender, country, photo, bio)
- `/editprofile` — Update any profile field (name, age, gender, country, photo, bio) anytime
- `/find` — Browse potential matches worldwide (no country restrictions)
- `/matches` — View your mutual matches, start chatting
- `/requests` — View incoming message requests (Accept / Decline)
- `/wholikedme` — See who liked you (founder / premium only)
- `/profile` — View your own profile with match count and translation stats
- `/stopchat` — End an active chat relay session
- `/help` — Full command reference
- `/admin` — Password-protected admin panel
- `/broadcast` — (admin) Send message to all users

## Key Features

### Age Verification
- Registration rejects users under 18 with a polite message
- 18+ enforced in both /register and /editprofile

### Worldwide Access
- No country priority or filtering in /find
- Every user from every country can match with everyone
- Founder-boosted profiles appear at the top of /find results

### Founder Account
- Telegram ID `7617842224` is the founder
- Hardcoded in `bot/states.py` as `FOUNDER_TELEGRAM_ID`
- Displays 👑 ✅ badges on profile
- Unlimited translations, all premium features permanently

### Auto-Translate
- Chat messages detect sender's language (langdetect)
- Translates to recipient's language if different (deep-translator → Google)
- Free users: 10 translated messages/day (per recipient)
- Founder/premium: unlimited translations
- Daily count resets each UTC day
- Translation note shown: `🌐 EN → ES` with italic translated text

### Message Requests (Free)
- Anyone can message anyone without matching first — completely free
- Tap 📩 **Request** on any profile card in /find
- Write an opening message (max 500 chars)
- Recipient gets a notification with Accept / Decline buttons
- If accepted: relay chat opens for both users
- If declined: sender is notified
- View incoming requests with /requests

### In-Bot Chat Relay
- Matched users (and accepted message requests) chat via the bot
- No phone numbers ever shared
- Photos and text both relayed
- Auto-translation applied to text messages in relay

## Paystack Premium Plans (ready — key not yet set)

- Weekly ₦600
- Monthly ₦1,500
- Yearly ₦12,000
- Currency map in `bot/states.py` shows local currency estimates for 25+ countries
- Add `PAYSTACK_SECRET_KEY` secret to activate payment flows

## Architecture decisions

- SQLite for simplicity; easy to swap to Postgres via `DATABASE_URL` env var
- ConversationHandler for guided multi-step registration and edit-profile flows
- In-bot message relay: matched users chat via the bot without exposing phone numbers
- Mutual like detection: when both users like each other, both get a "It's a Match!" notification
- Message requests stored in DB with pending/accepted/declined status
- Translation count tracked per user per UTC day in the User table
- Founder ID is hardcoded (not a secret) — it's a constant, not a credential

## Gotchas

- Bot uses polling mode; only one instance should run at a time
- PID lock at `bot/data/bot.pid` kills stale instances on startup
- Photos are stored as Telegram file_ids (not local files)
- PTBUserWarning about `per_message=False` is non-breaking — ignore it
- Translation uses Google Translate via deep-translator (no API key needed)

## User preferences

_Populate as you build._
