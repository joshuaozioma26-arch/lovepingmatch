from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from .states import GENDER_OPTIONS, REPORT_REASONS
from .premium import is_founder, is_premium_user, founder_badges, premium_badge


def gender_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton(g)] for g in GENDER_OPTIONS],
        one_time_keyboard=True,
        resize_keyboard=True
    )


def match_action_keyboard(candidate_tg_id: int):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("💚 Like",     callback_data=f"like:{candidate_tg_id}"),
            InlineKeyboardButton("❌ Skip",      callback_data=f"skip:{candidate_tg_id}"),
        ],
        [
            InlineKeyboardButton("⏭ Next",      callback_data=f"next:{candidate_tg_id}"),
            InlineKeyboardButton("📩 Request",  callback_data=f"msgreq:{candidate_tg_id}"),
        ],
        [InlineKeyboardButton("🚩 Report",      callback_data=f"report:{candidate_tg_id}")],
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


FLAG_MAP = {
    "nigeria": "🇳🇬", "mexico": "🇲🇽", "united states": "🇺🇸", "usa": "🇺🇸",
    "peru": "🇵🇪", "ecuador": "🇪🇨", "uk": "🇬🇧", "united kingdom": "🇬🇧",
    "canada": "🇨🇦", "brazil": "🇧🇷", "ghana": "🇬🇭", "kenya": "🇰🇪",
    "south africa": "🇿🇦", "india": "🇮🇳", "colombia": "🇨🇴", "argentina": "🇦🇷",
    "spain": "🇪🇸", "france": "🇫🇷", "germany": "🇩🇪", "italy": "🇮🇹",
    "philippines": "🇵🇭", "indonesia": "🇮🇩", "pakistan": "🇵🇰", "egypt": "🇪🇬",
    "turkey": "🇹🇷", "ukraine": "🇺🇦", "russia": "🇷🇺", "china": "🇨🇳",
    "japan": "🇯🇵", "south korea": "🇰🇷", "thailand": "🇹🇭", "vietnam": "🇻🇳",
    "malaysia": "🇲🇾", "singapore": "🇸🇬", "australia": "🇦🇺", "new zealand": "🇳🇿",
    "morocco": "🇲🇦", "ethiopia": "🇪🇹", "tanzania": "🇹🇿", "zimbabwe": "🇿🇼",
    "angola": "🇦🇴", "cameroon": "🇨🇲", "senegal": "🇸🇳", "ivory coast": "🇨🇮",
    "chile": "🇨🇱", "venezuela": "🇻🇪", "bolivia": "🇧🇴", "paraguay": "🇵🇾",
    "uruguay": "🇺🇾", "costa rica": "🇨🇷", "panama": "🇵🇦", "cuba": "🇨🇺",
    "dominican republic": "🇩🇴", "haiti": "🇭🇹", "jamaica": "🇯🇲",
}


def profile_text(user) -> str:
    country_lower = (user.country or "").lower()
    flag = FLAG_MAP.get(country_lower, "🌍")

    gender_icon = {"man": "👨", "woman": "👩", "non-binary": "🧑"}.get(
        (user.gender or "").lower(), "🧑"
    )

    # Build badge string
    badges = ""
    if is_founder(user.telegram_id):
        badges = f" {founder_badges()}"
    elif is_premium_user(user):
        badges = f" {premium_badge()}"

    lines = [
        f"💘 *{user.name}*{badges}, {user.age}",
        f"{gender_icon} {user.gender}  •  {flag} {user.country}",
    ]
    if user.bio:
        lines.append(f"\n_{user.bio}_")
    return "\n".join(lines)
