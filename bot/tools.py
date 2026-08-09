"""
Defines the tools the LLM can call, and executes them.
This is what lets the assistant decide *on its own* when a question needs
live data, document search, or a watchlist update — instead of the user
having to invoke a command.
"""
from datetime import datetime, timedelta

from services import finance_service, rag_service
from database import get_session, WatchlistItem

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_stock_quote",
            "description": "Get the live price, day change, and % change for a stock ticker.",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string", "description": "Stock ticker, e.g. AAPL"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_company_profile",
            "description": "Get basic company info: sector, market cap, exchange, HQ country.",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_company_news",
            "description": "Get recent news headlines for a company, from the last 7 days by default.",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_earnings_calendar",
            "description": "Get recent/upcoming earnings dates and EPS estimates vs actuals for a company.",
            "parameters": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_uploaded_documents",
            "description": "Search the user's previously uploaded financial documents (reports, filings, decks) for relevant passages.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "What to search for"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_watchlist",
            "description": "Add a company/ticker to the user's watchlist so it's included in daily briefs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "label": {"type": "string", "description": "Human-friendly company name"},
                    "alert_rule": {"type": "string", "description": "Optional custom alert condition, e.g. 'moves more than 5% in a day'"},
                },
                "required": ["symbol", "label"],
            },
        },
    },
]


def execute_tool(user_id: int, name: str, args: dict) -> str:
    """Routes a tool call to the right service and returns a string result."""
    if name == "get_stock_quote":
        return str(finance_service.get_quote(args.get("symbol", "")))

    if name == "get_company_profile":
        return str(finance_service.get_company_profile(args.get("symbol", "")))

    if name == "get_company_news":
        today = datetime.utcnow().date()
        week_ago = today - timedelta(days=7)
        return str(finance_service.get_company_news(args.get("symbol", ""), str(week_ago), str(today)))

    if name == "get_earnings_calendar":
        return str(finance_service.get_earnings_calendar(args.get("symbol", "")))

    if name == "search_uploaded_documents":
        chunks = rag_service.search_documents(user_id, args.get("query", ""))
        if not chunks:
            return "No relevant documents found. The user may not have uploaded any yet."
        return "\n---\n".join(chunks)

    if name == "add_to_watchlist":
        session = get_session()
        try:
            item = WatchlistItem(
                user_id=user_id,
                symbol=args.get("symbol", "").upper(),
                label=args.get("label", ""),
                alert_rule=args.get("alert_rule"),
            )
            session.add(item)
            session.commit()
            return f"Added {args.get('symbol')} to the watchlist."
        finally:
            session.close()

    return f"Unknown tool: {name}"
