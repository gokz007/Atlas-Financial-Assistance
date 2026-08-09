"""
Transcribes Telegram voice notes using Groq's free Whisper endpoint.
"""
from groq import Groq
import config

client = Groq(api_key=config.GROQ_API_KEY)


def transcribe(file_path: str) -> str:
    """file_path: path to a local audio file (e.g. downloaded .ogg from Telegram)."""
    with open(file_path, "rb") as f:
        transcription = client.audio.transcriptions.create(
            file=(file_path, f.read()),
            model=config.WHISPER_MODEL,
        )
    return transcription.text
