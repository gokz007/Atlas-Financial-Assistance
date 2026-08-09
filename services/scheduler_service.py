"""
Runs the daily brief job: for each onboarded user with a watchlist,
pull live data, synthesize a short brief, and send it via Telegram —
but only if something's actually noteworthy.
"""
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database import get_session, User, WatchlistItem
from services import llm_service, finance_service
from bot import prompts


async def send_daily_briefs(bot):
    session = get_session()
    users = session.query(User).filter_by(onboarded=True).all()

    for user in users:
        watchlist = session.query(WatchlistItem).filter_by(user_id=user.id).all()
        if not watchlist:
            continue

        data_snapshot = []
        today = datetime.utcnow().date()
        week_ago = today - timedelta(days=7)

        for item in watchlist:
            quote = finance_service.get_quote(item.symbol)
            news = finance_service.get_company_news(item.symbol, str(week_ago), str(today))
            data_snapshot.append({"symbol": item.symbol, "label": item.label, "quote": quote, "news": news})

        brief = llm_service.simple_chat(
            "You write concise, high-signal financial briefs.",
            prompts.DAILY_BRIEF_PROMPT.format(data=str(data_snapshot)),
        )

        if brief and "NOTHING_NOTEWORTHY" not in brief:
            await bot.send_message(chat_id=user.telegram_chat_id, text=f"Good morning ☀️\n\n{brief}")

    session.close()


def start_scheduler(bot, hour: int = 8, minute: int = 0):
    """
    Starts a single daily job at a fixed time (default 08:00 UTC).
    Per-user custom briefing_time is stored in the DB for a future enhancement —
    keeping this to one global trigger keeps the demo simple and reliable.
    """
    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_daily_briefs, "cron", hour=hour, minute=minute, args=[bot])
    scheduler.start()
    return scheduler
