# Atlas — AI Financial Assistant (Telegram)

A conversational financial assistant built entirely on free-tier services. No paid API keys required.

## What it does
- Natural onboarding conversation (no forms)
- Live stock quotes, company news, earnings data via Finnhub
- Upload a PDF (earnings report, filing) and ask questions about it
- Voice notes are transcribed and handled like text
- Images are interpreted (e.g. a chart screenshot)
- Daily proactive brief for watchlist companies, sent automatically
- Remembers conversation history and user profile across sessions

## 1. Get free API keys (5 minutes total)
1. **Telegram bot token** — message [@BotFather](https://t.me/BotFather) on Telegram, run `/newbot`, follow prompts, copy the token.
2. **Groq API key** — sign up free at https://console.groq.com → API Keys → Create key.
3. **Finnhub API key** — sign up free at https://finnhub.io/register → copy your API key from the dashboard.

## 2. Local setup
```bash
cd atlas-financial-assistant
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# open .env and paste in your 3 keys
```

## 3. Run it
```bash
python main.py
```
That's it — the bot is now live via polling. Open Telegram, find your bot, and start chatting.

The first message from any new user triggers onboarding automatically — no `/start` command needed, it just responds naturally.

## 4. Project structure
```
atlas-financial-assistant/
├── main.py                  # Entry point — wires everything together
├── config.py                 # Loads all settings from .env
├── database.py                # SQLite models: users, messages, watchlist
├── services/
│   ├── llm_service.py         # Groq chat + tool-calling + vision
│   ├── stt_service.py         # Groq Whisper voice transcription
│   ├── finance_service.py     # Finnhub live market data
│   ├── rag_service.py         # Local embeddings + Qdrant for document Q&A
│   └── scheduler_service.py   # Daily brief job (APScheduler)
├── bot/
│   ├── handlers.py            # Telegram message handlers (text/voice/photo/doc)
│   ├── tools.py                # Tool schemas + executor for LLM tool-calling
│   └── prompts.py             # System prompts (personality + rules)
└── requirements.txt
```

## 5. Deploying for the demo (optional but recommended)
Free options that keep the bot online without you running it locally:
- **Render.com** free web service — note polling mode works fine on Render's free tier as a "Background Worker" (not a web service, since it doesn't need to receive HTTP traffic). Push this repo to GitHub, connect it on Render, set the 3 env vars in the dashboard, deploy.
- Alternatively, just run `python main.py` locally during the judging window — perfectly valid for a hackathon demo.

## 6. Known trade-offs (by design, for a 3-day build)
- Daily brief runs on one global schedule (default 08:00 UTC) rather than per-user custom times — the DB field exists for a future per-user cron upgrade.
- No Google integrations (Gmail/Calendar/Drive) — explicitly optional in the brief, cut to protect quality of the core loop.
- Onboarding extraction uses a simple turn-count heuristic (finalizes after ~6 exchanges) rather than the model deciding "the conversation feels complete" — easy to refine later.

## 7. Extending it
- Add per-user briefing times: read `user.briefing_time` in `scheduler_service.py` and register one APScheduler job per user instead of a single global one.
- Add more tools in `bot/tools.py` (e.g. `compare_companies`, `get_sec_filing`) — the LLM will start using them automatically, no other code changes needed.