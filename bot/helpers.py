from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from .states import GENDER_OPTIONS, LOOKING_FOR_OPTIONS, REPORT_REASONS


def gender_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton(g)] for g in GENDER_OPTIONS],
        one_time_keyboard=True,
        resize_keyboard=True
    )


def looking_for_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton(g)] for g in LOOKING_FOR_OPTIONS],
        one_time_keyboard=True,
        resize_keyboard=True
    )


def match_action_keyboard(candidate_id: int):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("💚 Like", callback_data=f"like:{candidate_id}"),
            InlineKeyboardButton("❌ Skip", callback_data=f"skip:{candidate_id}"),
        ],
        [
            InlineKeyboardButton("⏭ Next", callback_data=f"next:{candidate_id}"),
            InlineKeyboardButton("🚩 Report", callback_data=f"report:{candidate_id}"),
        ],
    ])


def chat_keyboard(partner_telegram_id: int):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 Send Message", callback_data=f"chat:{partner_telegram_id}")],
        [InlineKeyboardButton("🚫 Stop Chatting", callback_data="stopchat")],
    ])


def report_reason_keyboard(target_tg_id: int):
    rows = []
    for reason in REPORT_REASONS:
        safe = reason.replace(" ", "_").replace("/", "-")
        rows.append([InlineKeyboardButton(reason, callback_data=f"report_reason:{target_tg_id}:{safe}")])
    rows.append([InlineKeyboardButton("❌ Cancel", callback_data="report_cancel")])
    return InlineKeyboardMarkup(rows)


def profile_text(user) -> str:
    flag_map = {
        "nigeria": "🇳🇬", "mexico": "🇲🇽", "united states": "🇺🇸", "usa": "🇺🇸",
        "peru": "🇵🇪", "ecuador": "🇪🇨", "uk": "🇬🇧", "united kingdom": "🇬🇧",
        "canada": "🇨🇦", "brazil": "🇧🇷", "ghana": "🇬🇭", "kenya": "🇰🇪",
        "south africa": "🇿🇦", "india": "🇮🇳", "colombia": "🇨🇴", "argentina": "🇦🇷",
    }
    country_lower = (user.country or "").lower()
    flag = flag_map.get(country_lower, "🌍")

    gender_icon = {"man": "👨", "woman": "👩", "non-binary": "🧑"}.get(
        (user.gender or "").lower(), "🧑"
    )

    lines = [
        f"💘 *{user.name}*, {user.age}",
        f"{gender_icon} {user.gender}  •  {flag} {user.country}",
    ]
    if user.bio:
        lines.append(f"\n_{user.bio}_")
    return "\n".join(lines)
