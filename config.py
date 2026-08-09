"""
Central configuration. Loads everything from .env so no secrets live in code.
"""
import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./atlas.db")
QDRANT_PATH = os.getenv("QDRANT_PATH", "./qdrant_data")

CHAT_MODEL = os.getenv("CHAT_MODEL", "llama-3.3-70b-versatile")
VISION_MODEL = os.getenv("VISION_MODEL", "llama-3.2-90b-vision-preview")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "whisper-large-v3")

# How many past turns to feed back into the model as short-term memory
MAX_HISTORY_TURNS = 12

if not TELEGRAM_BOT_TOKEN:
    print("[WARN] TELEGRAM_BOT_TOKEN is not set — the bot will not start.")
if not GROQ_API_KEY:
    print("[WARN] GROQ_API_KEY is not set — chat/vision/voice will fail.")
