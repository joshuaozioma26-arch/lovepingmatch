from enum import IntEnum, auto


class RegistrationState(IntEnum):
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


# Nigeria removed — users still register & match normally, just not boosted
PRIORITY_COUNTRIES = [
    "Mexico", "United States", "Peru", "Ecuador",
    "USA", "US", "MX", "PE", "EC"
]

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
