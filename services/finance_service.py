"""
Thin wrapper around Finnhub's free tier for live financial data.
Every function returns plain dicts/strings so the LLM can consume results directly.
"""
import requests
import config

BASE_URL = "https://finnhub.io/api/v1"


def _get(endpoint: str, params: dict):
    params["token"] = config.FINNHUB_API_KEY
    try:
        resp = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        return {"error": str(e)}


def get_quote(symbol: str) -> dict:
    """Live price, change, % change, day high/low."""
    data = _get("quote", {"symbol": symbol.upper()})
    if "error" in data or data.get("c") in (None, 0):
        return {"error": f"Could not fetch a live quote for {symbol}."}
    return {
        "symbol": symbol.upper(),
        "current_price": data.get("c"),
        "change": data.get("d"),
        "percent_change": data.get("dp"),
        "day_high": data.get("h"),
        "day_low": data.get("l"),
        "prev_close": data.get("pc"),
    }


def get_company_profile(symbol: str) -> dict:
    data = _get("stock/profile2", {"symbol": symbol.upper()})
    if not data:
        return {"error": f"No profile found for {symbol}."}
    return {
        "name": data.get("name"),
        "industry": data.get("finnhubIndustry"),
        "market_cap": data.get("marketCapitalization"),
        "country": data.get("country"),
        "exchange": data.get("exchange"),
        "website": data.get("weburl"),
    }


def get_company_news(symbol: str, from_date: str, to_date: str) -> list:
    """from_date/to_date format: YYYY-MM-DD"""
    data = _get("company-news", {"symbol": symbol.upper(), "from": from_date, "to": to_date})
    if isinstance(data, dict) and "error" in data:
        return []
    # Trim to the most relevant fields, top 5 stories
    return [
        {"headline": item.get("headline"), "summary": item.get("summary"), "source": item.get("source"), "url": item.get("url")}
        for item in data[:5]
    ]


def get_earnings_calendar(symbol: str) -> dict:
    data = _get("stock/earnings", {"symbol": symbol.upper()})
    if not data:
        return {"error": f"No earnings data found for {symbol}."}
    return {"recent_earnings": data[:4]}
