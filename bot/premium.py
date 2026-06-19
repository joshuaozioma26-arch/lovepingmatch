from datetime import datetime
from .states import FOUNDER_TELEGRAM_ID, CURRENCY_MAP, PLANS


def is_founder(telegram_id: int) -> bool:
    return telegram_id == FOUNDER_TELEGRAM_ID


def is_premium_user(user) -> bool:
    """Returns True if user has active premium or is founder."""
    if is_founder(user.telegram_id):
        return True
    if user.is_premium and user.premium_expires_at:
        return user.premium_expires_at > datetime.utcnow()
    return False


def founder_badges() -> str:
    return "👑 ✅"


def premium_badge() -> str:
    return "⭐"


def local_price_str(plan_key: str, country: str) -> str:
    """Returns a price string like '₦600/week (~$0.39)'"""
    plan = PLANS[plan_key]
    ngn = plan["price_ngn"]
    label = plan["label"].lower()
    base = f"₦{ngn:,}/{label}"

    country_lower = (country or "").lower()
    info = CURRENCY_MAP.get(country_lower)
    if not info:
        return base

    _, symbol, rate = info
    local_amt = ngn * rate
    if local_amt >= 10:
        approx = f"{symbol}{local_amt:,.0f}"
    elif local_amt >= 1:
        approx = f"{symbol}{local_amt:.2f}"
    else:
        approx = f"{symbol}{local_amt:.3f}"

    return f"{base} (~{approx})"


def premium_features_text(user) -> str:
    founder = is_founder(user.telegram_id)
    premium = is_premium_user(user)

    if founder:
        return (
            "👑 *Founder Account* — All premium features unlocked permanently:\n"
            "✅ Unlimited likes\n"
            "✅ See who liked you\n"
            "✅ Profile boost (shown first)\n"
            "✅ Unlimited message translation"
        )
    if premium:
        exp = user.premium_expires_at.strftime("%d %b %Y") if user.premium_expires_at else "?"
        return (
            f"⭐ *Premium* — Active until {exp}\n"
            "✅ Unlimited likes\n"
            "✅ See who liked you\n"
            "✅ Profile boost\n"
            "✅ Unlimited translation"
        )
    return (
        "💎 *Upgrade to Premium* for:\n"
        "• Unlimited likes\n"
        "• See who liked you\n"
        "• Profile boost\n"
        "• Unlimited message translation\n\n"
        "Use /premium to see plans."
    )
