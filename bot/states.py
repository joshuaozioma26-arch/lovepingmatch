from enum import IntEnum, auto

# ─── Founder ──────────────────────────────────────────────────────────────────
FOUNDER_TELEGRAM_ID = 7617842224

# ─── Translation limits ───────────────────────────────────────────────────────
FREE_TRANSLATIONS_PER_DAY = 10


class RegistrationState(IntEnum):
    NAME = auto()
    AGE = auto()
    GENDER = auto()
    COUNTRY = auto()
    PHOTO = auto()
    BIO = auto()


class EditProfileState(IntEnum):
    MENU = auto()
    NAME = auto()
    AGE = auto()
    GENDER = auto()
    COUNTRY = auto()
    PHOTO = auto()
    BIO = auto()


class ChatState(IntEnum):
    CHATTING = auto()


class ReportState(IntEnum):
    REASON = auto()


class MessageRequestState(IntEnum):
    WRITE_MESSAGE = auto()


GENDER_OPTIONS = ["Man", "Woman", "Non-binary"]
LOOKING_FOR_OPTIONS = ["Man", "Woman", "Anyone"]

REPORT_REASONS = [
    "Fake profile",
    "Harassment / abusive",
    "Inappropriate content",
    "Spam / scam",
    "Underage",
    "Other",
]

# Premium plans (ready for Paystack later)
PLANS = {
    "weekly":  {"label": "Weekly",  "price_ngn": 600,   "days": 7},
    "monthly": {"label": "Monthly", "price_ngn": 1500,  "days": 30},
    "yearly":  {"label": "Yearly",  "price_ngn": 12000, "days": 365},
}

# Approximate NGN → local currency rates for display only
CURRENCY_MAP = {
    "united states": ("USD", "$", 0.00065),
    "usa": ("USD", "$", 0.00065),
    "united kingdom": ("GBP", "£", 0.00052),
    "uk": ("GBP", "£", 0.00052),
    "canada": ("CAD", "CA$", 0.00089),
    "australia": ("AUD", "A$", 0.00099),
    "europe": ("EUR", "€", 0.00060),
    "germany": ("EUR", "€", 0.00060),
    "france": ("EUR", "€", 0.00060),
    "spain": ("EUR", "€", 0.00060),
    "mexico": ("MXN", "MX$", 0.011),
    "peru": ("PEN", "S/", 0.0024),
    "ecuador": ("USD", "$", 0.00065),
    "brazil": ("BRL", "R$", 0.0032),
    "ghana": ("GHS", "GH₵", 0.0098),
    "kenya": ("KES", "KSh", 0.084),
    "south africa": ("ZAR", "R", 0.012),
    "india": ("INR", "₹", 0.054),
    "colombia": ("COP", "COP$", 2.65),
    "argentina": ("ARS", "AR$", 0.65),
}
