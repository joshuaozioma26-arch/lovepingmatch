import os
from sqlalchemy import (
    create_engine, Column, Integer, String, Text,
    DateTime, Boolean, ForeignKey, text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "loveping.db")

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String(64))
    name = Column(String(128), nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(16), nullable=False)
    country = Column(String(64), nullable=False)
    bio = Column(Text, default="")
    photo_file_id = Column(String(256))
    is_active = Column(Boolean, default=True)
    looking_for = Column(String(16), default="any")
    created_at = Column(DateTime, default=datetime.utcnow)

    # Language & translation
    language = Column(String(10), default="en")
    daily_translation_count = Column(Integer, default=0)
    translation_reset_date = Column(DateTime)

    # Premium
    is_premium = Column(Boolean, default=False)
    premium_expires_at = Column(DateTime, nullable=True)

    sent_likes = relationship("Match", foreign_keys="Match.from_user_id", back_populates="from_user")
    received_likes = relationship("Match", foreign_keys="Match.to_user_id", back_populates="to_user")
    sent_messages = relationship("Message", foreign_keys="Message.sender_id", back_populates="sender")
    sent_requests = relationship("MessageRequest", foreign_keys="MessageRequest.from_user_id", back_populates="from_user")
    received_requests = relationship("MessageRequest", foreign_keys="MessageRequest.to_user_id", back_populates="to_user")


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True)
    from_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    to_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_mutual = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    from_user = relationship("User", foreign_keys=[from_user_id], back_populates="sent_likes")
    to_user = relationship("User", foreign_keys=[to_user_id], back_populates="received_likes")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text)
    photo_file_id = Column(String(256))
    sent_at = Column(DateTime, default=datetime.utcnow)
    is_read = Column(Boolean, default=False)

    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_messages")


class MessageRequest(Base):
    __tablename__ = "message_requests"

    id = Column(Integer, primary_key=True)
    from_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    to_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=False)
    photo_file_id = Column(String(256))
    # status: pending / accepted / declined
    status = Column(String(16), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)

    from_user = relationship("User", foreign_keys=[from_user_id], back_populates="sent_requests")
    to_user = relationship("User", foreign_keys=[to_user_id], back_populates="received_requests")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reported_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed = Column(Boolean, default=False)

    reporter = relationship("User", foreign_keys=[reporter_id])
    reported = relationship("User", foreign_keys=[reported_id])


def _existing_columns(conn, table: str) -> set:
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    return {row[1] for row in rows}  # row[1] is the column name


def run_migrations():
    """
    Safe ALTER TABLE migrations for SQLite.
    Adds any columns that exist in the ORM model but are missing from the
    live database (e.g. after a schema update on an existing deployment).
    Existing rows and data are untouched.
    """
    with engine.connect() as conn:
        existing = _existing_columns(conn, "users")

        new_columns = {
            "language":                "VARCHAR(10)  DEFAULT 'en'",
            "daily_translation_count": "INTEGER      DEFAULT 0",
            "translation_reset_date":  "DATETIME",
            "is_premium":              "BOOLEAN      DEFAULT 0",
            "premium_expires_at":      "DATETIME",
            "looking_for":             "VARCHAR(16)  DEFAULT 'any'",
        }

        for col, definition in new_columns.items():
            if col not in existing:
                conn.execute(
                    text(f"ALTER TABLE users ADD COLUMN {col} {definition}")
                )

        conn.commit()


def init_db():
    Base.metadata.create_all(bind=engine)
    run_migrations()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
