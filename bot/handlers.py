"""
Telegram update handlers. This is where a raw message becomes a
context-aware, tool-using conversation turn.
"""
import os
import json
import tempfile

from telegram import Update
from telegram.ext import ContextTypes

from database import get_session, User, Message
from services import llm_service, stt_service, rag_service
from bot import tools, prompts
import config


def _get_or_create_user(chat_id: str) -> User:
    session = get_session()
    user = session.query(User).filter_by(telegram_chat_id=str(chat_id)).first()
    if not user:
        user = User(telegram_chat_id=str(chat_id))
        session.add(user)
        session.commit()
        session.refresh(user)
    session.close()
    return user


def _save_message(user_id: int, role: str, content: str):
    session = get_session()
    session.add(Message(user_id=user_id, role=role, content=content))
    session.commit()
    session.close()


def _recent_history(user_id: int) -> list:
    session = get_session()
    msgs = (
        session.query(Message)
        .filter_by(user_id=user_id)
        .order_by(Message.created_at.desc())
        .limit(config.MAX_HISTORY_TURNS)
        .all()
    )
    session.close()
    msgs.reverse()
    return [{"role": m.role, "content": m.content} for m in msgs]


async def _run_onboarding_turn(update: Update, user: User, user_text: str):
    history = _recent_history(user.id)
    messages = [{"role": "system", "content": prompts.ONBOARDING_SYSTEM_PROMPT}] + history
    messages.append({"role": "user", "content": user_text})

    reply = llm_service.simple_chat(prompts.ONBOARDING_SYSTEM_PROMPT, user_text) if not history \
        else llm_service.chat_with_tools(messages, tools=[], tool_executor=lambda n, a: "")

    _save_message(user.id, "user", user_text)
    _save_message(user.id, "assistant", reply)
    await update.message.reply_text(reply)

    # After a few exchanges, try extracting a profile. Cheap heuristic: 5+ turns.
    if len(history) >= 6:
        await _finalize_onboarding(update, user)


async def _finalize_onboarding(update: Update, user: User):
    history = _recent_history(user.id)
    convo_text = "\n".join(f"{m['role']}: {m['content']}" for m in history)
    extraction = llm_service.simple_chat(
        "You extract structured data and return only valid JSON.",
        prompts.EXTRACTION_PROMPT.format(conversation=convo_text),
    )
    try:
        profile = json.loads(extraction)
    except json.JSONDecodeError:
        profile = {}

    session = get_session()
    db_user = session.query(User).filter_by(id=user.id).first()
    db_user.role = profile.get("role")
    db_user.interests = profile.get("interests")
    db_user.briefing_time = profile.get("briefing_time")
    db_user.onboarded = True
    session.commit()
    session.close()


async def _run_normal_turn(update: Update, user: User, user_text: str):
    history = _recent_history(user.id)
    has_documents = rag_service.user_has_documents(user.id)
    system_prompt = prompts.BASE_SYSTEM_PROMPT.format(
        user_role=user.role or "a finance professional",
        user_interests=user.interests or "not yet known",
        has_documents="Yes" if has_documents else "No",
    )
    messages = [{"role": "system", "content": system_prompt}] + history
    messages.append({"role": "user", "content": user_text})

    reply = llm_service.chat_with_tools(
        messages,
        tools=tools.TOOL_SCHEMAS,
        tool_executor=lambda name, args: tools.execute_tool(user.id, name, args),
    )

    _save_message(user.id, "user", user_text)
    _save_message(user.id, "assistant", reply)
    await update.message.reply_text(reply)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = _get_or_create_user(update.effective_chat.id)
    user_text = update.message.text

    if not user.onboarded:
        await _run_onboarding_turn(update, user, user_text)
    else:
        await _run_normal_turn(update, user, user_text)


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = _get_or_create_user(update.effective_chat.id)
    voice_file = await update.message.voice.get_file()

    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
        await voice_file.download_to_drive(tmp.name)
        transcript = stt_service.transcribe(tmp.name)
    os.unlink(tmp.name)

    if not user.onboarded:
        await _run_onboarding_turn(update, user, transcript)
    else:
        await _run_normal_turn(update, user, transcript)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = _get_or_create_user(update.effective_chat.id)
    photo_file = await update.message.photo[-1].get_file()
    caption = update.message.caption or "What should I know about this?"

    description = llm_service.describe_image(photo_file.file_path, caption)
    _save_message(user.id, "user", f"[sent an image] {caption}")
    _save_message(user.id, "assistant", description)
    await update.message.reply_text(description)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = _get_or_create_user(update.effective_chat.id)
    doc = update.message.document

    if not doc.file_name.lower().endswith(".pdf"):
        await update.message.reply_text("I can currently read PDF reports — send it as a PDF and I'll dig in.")
        return

    tg_file = await doc.get_file()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        await tg_file.download_to_drive(tmp.name)
        chunk_count = rag_service.ingest_pdf(user.id, tmp.name, doc.file_name)
    os.unlink(tmp.name)

    reply = (
        f"Got it — I've read through {doc.file_name}. Ask me anything about it: "
        "key numbers, risks, how it compares to a prior period, whatever's useful."
    )
    _save_message(user.id, "assistant", reply)
    await update.message.reply_text(reply)
