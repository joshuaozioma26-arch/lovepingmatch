---
name: LovePing feature map
description: Which bot file owns which feature; decisions made during implementation
---

# Feature ownership

| Feature | File |
|---|---|
| DB schema | bot/database.py |
| Founder/premium checks | bot/premium.py |
| Auto-translate logic | bot/translate.py |
| Message requests (send/accept/decline) | bot/msgrequest.py |
| Edit profile conversation | bot/editprofile.py |
| Core commands + relay | bot/commands.py |
| Handler registration | bot/main.py |
| Keyboards + profile text | bot/helpers.py |
| States, FOUNDER_ID, PLANS, CURRENCY_MAP | bot/states.py |
| Admin panel | bot/admin.py |

# Key constants (not sensitive)
- `FOUNDER_TELEGRAM_ID = 7617842224` in bot/states.py
- Free translations per day: 10 (FREE_TRANSLATIONS_PER_DAY in states.py)

# Decisions

## Message request UX
- Triggered from /find via "📩 Request" button (callback `msgreq:{tg_id}`)
- Sets `context.user_data["msg_req_pending"]` — next text message captured by relay_message
- No separate ConversationHandler (avoids collision with relay_message catch-all)
- **Why:** ConversationHandler can't be initiated from a CallbackQuery in a simple way without complex entry_point patterns; user_data flag is simpler and reliable.

## Translation
- Uses deep-translator + langdetect (no API key needed)
- Detects sender language, translates for recipient, counts against recipient's daily quota
- **Why:** The recipient pays the quota cost because they're the one receiving the translation benefit.

## Worldwide access
- PRIORITY_COUNTRIES removed entirely; /find orders by created_at desc
- Founder profile gets sort key 0 (shown first) for profile boost
- **Why:** User asked for no country filters at all.

## Paystack
- Plans and CURRENCY_MAP are already coded in states.py and premium.py
- Payment flow NOT yet activated (waiting for PAYSTACK_SECRET_KEY secret)
- When key is added: build Paystack initialize + verify endpoints, add /premium command
