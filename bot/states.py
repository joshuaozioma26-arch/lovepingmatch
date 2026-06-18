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


PRIORITY_COUNTRIES = [
    "Nigeria", "Mexico", "United States", "Peru", "Ecuador",
    "USA", "US", "NG", "MX", "PE", "EC"
]

GENDER_OPTIONS = ["Man", "Woman", "Non-binary"]
LOOKING_FOR_OPTIONS = ["Man", "Woman", "Anyone"]
