import logging
from datetime import datetime, date

logger = logging.getLogger(__name__)

# Language pairs we actively translate between
# Format: (src_lang, dest_lang) -> True
TRANSLATE_PAIRS = {
    ("en", "es"), ("es", "en"),
    ("en", "fr"), ("fr", "en"),
    ("en", "pt"), ("pt", "en"),
    ("en", "de"), ("de", "en"),
    ("en", "ar"), ("ar", "en"),
    ("en", "yo"), ("yo", "en"),  # Yoruba
    ("en", "ha"), ("ha", "en"),  # Hausa
    ("es", "pt"), ("pt", "es"),
}


def _detect(text: str) -> str:
    try:
        from langdetect import detect, LangDetectException
        return detect(text)
    except Exception:
        return "en"


def _translate(text: str, src: str, dest: str) -> str | None:
    try:
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source=src, target=dest).translate(text)
    except Exception as e:
        logger.warning(f"Translation failed ({src}→{dest}): {e}")
        return None


def detect_and_store(text: str, user, db) -> str:
    """Detect language of text, update user.language if different. Returns detected lang."""
    lang = _detect(text)
    if lang and lang != user.language:
        user.language = lang
        db.commit()
    return lang or user.language


def should_translate(src_lang: str, dest_lang: str) -> bool:
    if src_lang == dest_lang:
        return False
    return (src_lang, dest_lang) in TRANSLATE_PAIRS or True  # attempt all pairs


def can_translate(user, is_founder: bool = False) -> bool:
    from .states import FREE_TRANSLATIONS_PER_DAY
    if is_founder or user.is_premium:
        return True
    today = date.today()
    reset = user.translation_reset_date
    if reset is None or reset.date() < today:
        return True  # new day, reset
    return user.daily_translation_count < FREE_TRANSLATIONS_PER_DAY


def record_translation(user, db):
    from .states import FREE_TRANSLATIONS_PER_DAY
    today = datetime.utcnow()
    reset = user.translation_reset_date
    if reset is None or reset.date() < today.date():
        user.daily_translation_count = 1
        user.translation_reset_date = today
    else:
        user.daily_translation_count += 1
    db.commit()


def translations_remaining(user, is_founder: bool = False) -> int | str:
    from .states import FREE_TRANSLATIONS_PER_DAY
    if is_founder or user.is_premium:
        return "∞"
    today = date.today()
    reset = user.translation_reset_date
    if reset is None or reset.date() < today:
        return FREE_TRANSLATIONS_PER_DAY
    used = user.daily_translation_count
    return max(0, FREE_TRANSLATIONS_PER_DAY - used)


def try_translate_message(text: str, sender, recipient, db, is_founder_sender: bool = False) -> tuple[str | None, str | None]:
    """
    Detect sender's language, translate to recipient's language if different.
    Returns (translated_text, note) or (None, None) if no translation needed/possible.
    """
    if not text or len(text.strip()) < 2:
        return None, None

    src_lang = detect_and_store(text, sender, db)
    dest_lang = recipient.language or "en"

    if src_lang == dest_lang:
        return None, None

    if not can_translate(recipient, is_founder_sender):
        remaining = translations_remaining(recipient, is_founder_sender)
        return None, f"_(Translation limit reached — {remaining} left today)_"

    translated = _translate(text, src_lang, dest_lang)
    if not translated or translated.strip() == text.strip():
        return None, None

    record_translation(recipient, db)
    note = f"🌐 _{src_lang.upper()} → {dest_lang.upper()}_"
    return translated, note
