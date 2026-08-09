"""
SQLite database via SQLAlchemy. This is where all "memory" lives:
- User profile (role, interests, briefing time, onboarding status)
- Conversation history (for short-term context)
- Watchlist (companies/tickers the user asked to be tracked)
"""
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

import config

engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_chat_id = Column(String, unique=True, index=True, nullable=False)
    onboarded = Column(Boolean, default=False)

    role = Column(String, nullable=True)              # investor, analyst, founder, student...
    interests = Column(Text, nullable=True)            # free text summary, updated over time
    briefing_time = Column(String, nullable=True)      # e.g. "08:00"
    timezone = Column(String, default="Asia/Kolkata")

    created_at = Column(DateTime, default=datetime.utcnow)

    messages = relationship("Message", back_populates="user", cascade="all, delete-orphan")
    watchlist = relationship("WatchlistItem", back_populates="user", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    role = Column(String)          # "user" or "assistant"
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="messages")


class WatchlistItem(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    symbol = Column(String)        # e.g. "AAPL"
    label = Column(String)         # e.g. "Apple" — human-friendly name
    alert_rule = Column(String, nullable=True)  # e.g. "notify if moves > 5% in a day"
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="watchlist")


def init_db():
    Base.metadata.create_all(bind=engine)


def get_session():
    return SessionLocal()
