"""
Entry point. Run with: python main.py
Uses polling (not webhooks) so it works with zero deployment config —
just run it and the bot is live. Switch to webhook mode later for Render deployment
(see README).
"""
from telegram.ext import ApplicationBuilder, MessageHandler, filters

import config
from database import init_db
from bot import handlers
from services.scheduler_service import start_scheduler


def main():
    init_db()

    app = ApplicationBuilder().token(config.TELEGRAM_BOT_TOKEN).build()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_text))
    app.add_handler(MessageHandler(filters.VOICE, handlers.handle_voice))
    app.add_handler(MessageHandler(filters.PHOTO, handlers.handle_photo))
    app.add_handler(MessageHandler(filters.Document.ALL, handlers.handle_document))

    async def _post_init(application):
        start_scheduler(application.bot)
        print("Atlas is live. Scheduler started for daily briefs.")

    app.post_init = _post_init

    print("Starting Atlas Financial Assistant (polling mode)...")
    app.run_polling()


if __name__ == "__main__":
    main()
