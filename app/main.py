"""Versioned API and responsive web application."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from datetime import datetime, timezone
from pathlib import Path
import base64
import html
import json
import os
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest, urlopen

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.analysis.indicators import analyze_candles
from app.analysis.candles import continuity_error, epoch_milliseconds, ohlc_error
from app.analysis.analyst import TIMEFRAMES, build_analyst_report
from app.analysis.market_signal import build_market_signal_report
from app.cache import TTLCache
from app.security import AccessControlMiddleware
from app.request_budget import GlobalRequestBudgetMiddleware
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter, BinanceFuturesResearchError
from app.exchanges.coinbase import CoinbaseAdapter
from app.exchanges.bybit import BybitAdapter
from app.exchanges.kraken import KrakenAdapter
from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError
from app.exchanges.coinlore import CoinLoreAdapter, CoinLoreDataError

app = FastAPI(
    title="Crypto Live Data Network API",
    description="Source-aware cryptocurrency market data, technical analysis, and AI-friendly JSON APIs. Venue identity and timestamp semantics are preserved.",
    version="0.5.0",
)
binance_adapter = BinanceSpotAdapter()
binance_futures_research_adapter = BinanceFuturesResearchAdapter()
coinbase_adapter = CoinbaseAdapter()
bybit_adapter = BybitAdapter()
kraken_adapter = KrakenAdapter()
coinpaprika_adapter = CoinPaprikaAdapter()
coinlore_adapter = CoinLoreAdapter()
_ANALYST_FETCH_EXECUTOR = ThreadPoolExecutor(max_workers=24)
ANALYST_CANDLE_LIMIT = 250
ANALYST_MAX_TRADE_AGE_SECONDS = 30
ANALYST_MAX_EVENT_SKEW_SECONDS = 5
ANALYSIS_CANDLE_CACHE_TTL_SECONDS = 15
_BINANCE_ANALYSIS_INTERVAL_MS = {
    "1s": 1_000, "1m": 60_000, "3m": 180_000, "5m": 300_000,
    "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
    "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000,
    "3d": 259_200_000,
}
ANALYSIS_MAX_RECEIPT_AGE_MS = 30_000
ANALYSIS_SOURCE_MAX_EXTRA_AGE_MS = 15_000
_BINANCE_ANALYSIS_CACHE = TTLCache(ttl_seconds=ANALYSIS_CANDLE_CACHE_TTL_SECONDS, max_entries=256)
_MULTI_TIMEFRAME_CANDLE_CACHE = TTLCache(ttl_seconds=ANALYSIS_CANDLE_CACHE_TTL_SECONDS, max_entries=128)
MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS = 12.0
_RESEARCH_SUMMARY_CANDLE_CACHE = TTLCache(ttl_seconds=ANALYSIS_CANDLE_CACHE_TTL_SECONDS, max_entries=256)
WEB_DIR = Path(__file__).parent / "web"
app.add_middleware(GlobalRequestBudgetMiddleware)
app.add_middleware(AccessControlMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://new-research-market-dashboard.onrender.com",
        "http://localhost:5173",
    ],
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
    expose_headers=["Retry-After"],
    allow_credentials=False,
    max_age=600,
)
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

def _find_request_budget_middleware(app_instance):
    current = app_instance.middleware_stack
    visited = set()
    while current is not None and id(current) not in visited:
        if isinstance(current, GlobalRequestBudgetMiddleware):
            return current
        visited.add(id(current))
        current = getattr(current, "app", None)
    return None


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/asset/{coin_id}", include_in_schema=False)
def asset_research_page(coin_id: str):
    """Serve a shareable research page for a numeric CoinLore asset ID."""
    if not re.fullmatch(r"\d{1,20}", coin_id):
        raise HTTPException(status_code=404, detail="Unknown or invalid asset ID.")
    return FileResponse(WEB_DIR / "index.html")


@app.get("/coin/{symbol}", include_in_schema=False)
def coin_page(symbol: str):
    """Serve a shareable venue-pair research page for a validated Binance symbol."""
    if not re.fullmatch(r"[A-Z0-9]{5,20}", symbol.upper()):
        raise HTTPException(status_code=404, detail="Unknown or invalid market pair.")
    return FileResponse(WEB_DIR / "index.html")


def _upstream_http_error(exc: ExchangeDataError, source: str) -> HTTPException:
    headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
    status_code = (
        exc.status_code
        if exc.status_code in (403, 451)
        else 503 if exc.status_code in (418, 429)
        else 502
    )
    return HTTPException(
        status_code=status_code,
        detail={
            "source": source, "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after, "data_status": "unavailable",
            "retry_policy": "Honor the source Retry-After value and use backoff; do not retry in a tight loop.",
        },
        headers=headers,
    )


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    """Application process health; does not certify upstream market-data freshness."""
    return {
        "status": "ok", "service": "crypto-live-data-network-api",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "status": "not_checked",
            "message": "Health verifies the application process only; use /api/v1/data-quality for configured sources and market endpoints for live connectivity.",
            "live_verified": False,
        },
    }


HOURLY_RESEARCH_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
HOURLY_RESEARCH_CANDLES = 100


HOURLY_PUBLISHED_REPORT_API_URL = (
    "https://api.github.com/repos/subediujwal/crypto-live-data-network/contents/docs/research"
)
HOURLY_PUBLISHED_REPORT_BLOB_URL = (
    "https://github.com/subediujwal/crypto-live-data-network/blob/main/docs/research"
)
HOURLY_PUBLISHED_REPORT_TIMEOUT_SECONDS = 8
_HOURLY_PUBLISHED_REPORT_CACHE = TTLCache(ttl_seconds=60, max_entries=2)
_HOURLY_PUBLISHED_LAST_GOOD: dict[str, tuple[dict, float]] = {}


def _fetch_hourly_published_file(filename: str, *, cache_bust: bool = False) -> dict:
    """Fetch and validate one private-repository JSON file using the server-side read token."""
    if filename not in {"latest.json", "history.json", "last-successful.json"}:
        raise ValueError("Unsupported hourly research archive file.")
    token = os.getenv("GITHUB_RESEARCH_READ_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Server-side GITHUB_RESEARCH_READ_TOKEN is not configured.")
    url = f"{HOURLY_PUBLISHED_REPORT_API_URL}/{filename}?ref=main"
    request = URLRequest(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "Cache-Control": "no-cache, no-store" if cache_bust else "no-cache",
        "User-Agent": "CryptoLiveDataNetwork-HourlyResearch/1.0",
    })
    try:
        with urlopen(request, timeout=HOURLY_PUBLISHED_REPORT_TIMEOUT_SECONDS) as response:
            raw = response.read()
    except HTTPError as exc:
        raise RuntimeError(f"Private GitHub hourly archive returned HTTP {exc.code} for {filename}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Private GitHub hourly archive could not be reached for {filename}: {exc}") from exc
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"GitHub Contents API returned invalid JSON for {filename}.") from exc
    if not isinstance(envelope, dict) or envelope.get("encoding") != "base64":
        raise RuntimeError(f"GitHub Contents API returned an unsupported file encoding for {filename}.")
    encoded_content = envelope.get("content")
    if not isinstance(encoded_content, str) or not encoded_content.strip():
        raise RuntimeError(f"GitHub Contents API returned no file content for {filename}.")
    try:
        file_bytes = base64.b64decode(encoded_content, validate=False)
        payload = json.loads(file_bytes.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Private GitHub archive contains invalid JSON in {filename}.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("reports", []), list):
        raise RuntimeError(f"Private GitHub archive has an invalid object schema in {filename}.")
    if filename in {"latest.json", "last-successful.json"}:
        if payload.get("report_type") != "hourly_market_research":
            raise RuntimeError(f"Published hourly report has an unexpected report type in {filename}.")
        if not isinstance(payload.get("generated_at"), str):
            raise RuntimeError(f"Published hourly report is missing generated_at in {filename}.")
        if payload.get("coverage") != list(HOURLY_RESEARCH_SYMBOLS):
            raise RuntimeError(f"Published hourly report has unexpected symbol coverage in {filename}.")
        if payload.get("timeframe") != "1h" or payload.get("requested_candles") != HOURLY_RESEARCH_CANDLES:
            raise RuntimeError(f"Published hourly report has an unexpected candle window in {filename}.")
        if payload.get("status") not in {"completed", "partial", "unavailable"}:
            raise RuntimeError(f"Published hourly report has an invalid status in {filename}.")
        if (payload.get("status") == "unavailable" and payload.get("reports")) or (
            payload.get("status") in {"completed", "partial"} and not payload.get("reports")
        ):
            raise RuntimeError(f"Published hourly report status does not match its report list in {filename}.")
        if filename == "last-successful.json" and payload.get("status") not in {"completed", "partial"}:
            raise RuntimeError("Published last-successful report is not a successful or partial run.")
    elif payload.get("schema_version") != "1.0":
        raise RuntimeError("Published hourly history has an unsupported schema version.")
    return payload


def _load_hourly_published_report(report_name: str, *, cache_bust: bool = False) -> dict:
    if report_name == "history":
        history = _fetch_hourly_published_file("history.json", cache_bust=cache_bust)
        history["archive_file"] = "history.json"
        return history

    latest = _fetch_hourly_published_file("latest.json", cache_bust=cache_bust)
    if latest.get("status") != "unavailable" and latest.get("reports"):
        latest["archive_file"] = "latest.json"
        return latest

    try:
        last_successful = _fetch_hourly_published_file("last-successful.json", cache_bust=cache_bust)
    except RuntimeError:
        return latest

    combined = dict(last_successful)
    combined.update({
        "status": "stale",
        "stale": True,
        "stale_reason": "The latest publisher attempt contained no successful market reports.",
        "last_successful_status": last_successful.get("status"),
        "latest_attempt_at": latest.get("generated_at"),
        "latest_attempt_status": latest.get("status"),
        "latest_attempt_errors": latest.get("errors", []),
        "latest_attempt_generation_mode": latest.get("generation_mode"),
        "archive_file": "last-successful.json",
    })
    return combined


def get_hourly_research_report(report_name: str, force: bool = False) -> dict:
    """Read a persisted report; force bypasses only the archive-read cache."""
    if report_name not in {"latest", "history"}:
        raise HTTPException(status_code=404, detail="Hourly research report not found.")
    if force:
        _HOURLY_PUBLISHED_REPORT_CACHE.clear()
    try:
        payload, cache_status, cache_age = _HOURLY_PUBLISHED_REPORT_CACHE.get_or_create(
            report_name, lambda: _load_hourly_published_report(report_name, cache_bust=force)
        )
        result = dict(payload)
        archive_file = payload.get("archive_file", report_name + ".json")
        result.update({
            "storage": "github_repository",
            "report_source_url": f"{HOURLY_PUBLISHED_REPORT_BLOB_URL}/{archive_file}",
            "cache_status": cache_status,
            "cache_age_seconds": cache_age,
            "stale": bool(payload.get("stale", False)),
        })
        _HOURLY_PUBLISHED_LAST_GOOD[report_name] = (dict(result), time.monotonic())
        return result
    except Exception as exc:
        last_good = _HOURLY_PUBLISHED_LAST_GOOD.get(report_name)
        if last_good is not None:
            cached_payload, cached_at = last_good
            result = dict(cached_payload)
            result.update({
                "cache_status": "stale_fallback",
                "cache_age_seconds": round(max(0.0, time.monotonic() - cached_at), 3),
                "stale": True,
                "fetch_error": str(exc),
            })
            return result
        raise HTTPException(status_code=503, detail={
            "error": f"Published hourly research {report_name} is unavailable: {exc}",
            "data_status": "unavailable",
        }) from exc


@app.get("/api/v1/research/hourly/latest", tags=["Hourly research"])
def get_hourly_research_latest(force: bool = Query(default=False)) -> dict:
    return get_hourly_research_report("latest", force)


@app.get("/api/v1/research/hourly/history", tags=["Hourly research"])
def get_hourly_research_history(force: bool = Query(default=False)) -> dict:
    return get_hourly_research_report("history", force)

@app.get("/api/v1/research/binance-futures/{symbol}", tags=["AI research"])
def get_binance_futures_research(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=30, le=500),
) -> dict:
    """Fetch a cached, read-only USD-M Futures market research snapshot on demand."""
    try:
        return binance_futures_research_adapter.get_research(symbol, interval=interval, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except BinanceFuturesResearchError as exc:
        status = 451 if exc.status_code == 451 else 403 if exc.status_code == 403 else 503 if exc.status_code in (418, 429) else 502
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "source": "binance_futures", "error": str(exc),
            "upstream_status": exc.status_code, "retry_after": exc.retry_after,
            "data_status": "unavailable",
        }, headers=headers) from exc


@app.get("/api/v1/data-quality", tags=["data"])
def data_quality() -> dict:
    return {
        "status": "configured_not_checked", "live_verified": False, "sources_configured": 7,
        "sources": [
            {"exchange": "binance", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["ticker_price", "recent_trade", "rolling_24h_statistics", "ohlcv_klines"],
             "limitations": ["Ticker endpoint has no source event timestamp; use recent_trade for event-time freshness.", "Recent trade is live_verified only when event age is within the requested threshold.", "Kline timestamps are candle boundaries, not latest-trade timestamps."]},
            {"exchange": "binance_futures", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["mark_and_index_price", "funding_history", "open_interest", "open_interest_history", "taker_flow", "global_long_short_ratio", "order_book_depth", "completed_ohlcv"],
             "limitations": ["USD-M Futures public market data only; no account or order endpoints.", "Each section is loaded only when requested and cached for 60 seconds.", "Top-trader ratio endpoints requiring an API key are intentionally omitted.", "Historical liquidation event stream is not included; no liquidation risk score is produced."]},
            {"exchange": "coinbase", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["recent_trade", "ohlcv_candles"],
             "limitations": ["Recent trade is live_verified only when event age is within the requested threshold.", "Candle start is a bucket boundary, not a latest-trade timestamp.", "Public candle endpoint is window-limited to 350 records."]},
            {"provider": "coinpaprika", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["top_market_cap_tickers", "aggregated_usd_prices"],
             "limitations": ["Free endpoint requires no API key; 20,000 requests/month per IP and up to 2,000 assets.", "Free data refreshes on average every five minutes; personal use and attribution required.", "Aggregated prices are not exchange-specific trades."]},
            {"provider": "coinlore", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["top_10000_market_cap_rankings", "aggregated_usd_prices"],
             "limitations": ["Keyless API; CoinLore documents free personal and commercial use with visible attribution.", "No monthly quota; fair-use guidance recommends about one request per second and caching.", "Market snapshots refresh every few minutes; dashboard refreshes every five minutes.", "Aggregated prices are not exchange-specific trades."]},
            {"exchange": "bybit", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "linear_derivatives_tickers", "inverse_derivatives_tickers", "spot_ohlcv_klines"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kline timestamps are candle bucket boundaries, not latest-trade timestamps.", "Bybit Spot candles are used only as a separately attributed fallback when Binance candles fail.", "Only markets listed on Bybit are available."]},
            {"exchange": "kraken", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "best_bid_ask", "24h_volume"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kraken uses venue-native pair identifiers such as XBTUSD."]},
        ],
        "message": "Four spot/venue adapters, one Binance USD-M Futures research adapter, and two aggregated global asset-data providers are configured. This endpoint does not probe upstream connectivity.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/coins/top-market-cap", tags=["global asset directory"])
def get_top_market_cap_coins() -> dict:
    """Return the top 100 aggregated USD assets ranked by reported market capitalization."""
    try:
        return coinpaprika_adapter.get_top_market_cap(limit=100)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except CoinPaprikaDataError as exc:
        # Keep the Top 100 directory usable if CoinPaprika is unavailable.
        # CoinLore's keyless asset catalogue is an explicitly labelled fallback;
        # it is aggregated data, not exchange-specific or live-verified.
        try:
            fallback = coinlore_adapter.get_directory(page=1, limit=100)
            coins = fallback.get("coins")
            if not isinstance(coins, list) or not coins:
                raise CoinLoreDataError("CoinLore fallback returned no valid ranked assets.")
            return {
                **fallback,
                "source": fallback.get("source", "CoinLore API v2"),
                "fallback_for": "CoinPaprika Top 100",
                "fallback_reason": str(exc),
                "sort": "provider_market_cap_rank_ascending",
                "limit": 100,
                "data_status": "aggregated_fallback_not_exchange_specific",
                "live_verified": False,
                "limitations": [
                    *(fallback.get("limitations") or []),
                    "Fallback is used only when CoinPaprika Top 100 is unavailable.",
                    "CoinLore rank and quotes are aggregated provider observations, not exchange-specific trades or executable liquidity.",
                ],
            }
        except CoinLoreDataError as fallback_exc:
            status = 429 if fallback_exc.status_code == 429 else 503
            raise HTTPException(status_code=status, detail={
                "source": "coinpaprika_and_coinlore",
                "error": str(fallback_exc),
                "primary_upstream_error": str(exc),
                "upstream_status": fallback_exc.status_code,
                "data_status": "unavailable",
                "message": "Both Top 100 market-data sources are temporarily unavailable.",
            }) from fallback_exc


@app.get("/api/v1/coin-research/{coin_id}", tags=["coin research"])
def get_coin_research(coin_id: str) -> dict:
    """Return all available CoinLore detail sections for one provider asset ID."""
    if not re.fullmatch(r"\d{1,20}", coin_id):
        raise HTTPException(status_code=422, detail="Asset ID must be a numeric CoinLore provider ID.")
    try:
        return coinlore_adapter.get_coin_research(coin_id)
    except CoinLoreDataError as exc:
        raise HTTPException(status_code=503, detail={
            "source": "coinlore", "error": str(exc),
            "upstream_status": exc.status_code, "retry_after": exc.retry_after,
            "data_status": "unavailable",
        }) from exc


@app.get("/api/v1/coins/top-market-cap-10000", tags=["global asset directory"])
@app.get("/api/v1/coins/top-market-cap-1000", tags=["global asset directory"], include_in_schema=False)
def get_top_10000_market_cap_coins():
    """Return only a complete cached snapshot; never fetch 100 provider pages in a GET."""
    snapshot = coinlore_adapter.get_cached_top_market_cap()
    if snapshot is not None:
        return snapshot

    refresh_status = coinlore_adapter.refresh_status()
    headers = {"Retry-After": "5"} if refresh_status.get("status") == "refreshing" else {}
    return JSONResponse(
        status_code=202,
        headers=headers,
        content={
            "status": "not_ready",
            "data_status": "unavailable",
            "message": (
                "No complete Top 10,000 snapshot is cached. Inspect the status endpoint "
                "and explicitly start collection with POST /api/v1/coins/top-market-cap-10000/refresh."
            ),
            "refresh_status": refresh_status,
        },
    )


@app.get("/api/v1/coins/top-market-cap-10000/status", tags=["global asset directory"])
def get_top_10000_market_cap_refresh_status() -> dict:
    """Read refresh state without starting or waiting for provider work."""
    status = coinlore_adapter.refresh_status()
    if status.get("status") == "ready":
        snapshot = coinlore_adapter.get_cached_top_market_cap()
        if snapshot is not None:
            return {**status, "snapshot": snapshot}
        return coinlore_adapter.refresh_status()
    return status


@app.post("/api/v1/coins/top-market-cap-10000/refresh", tags=["global asset directory"])
def restart_top_10000_market_cap_refresh() -> dict:
    """Retry a failed Top 10,000 refresh after the provider cooldown."""
    status = coinlore_adapter.start_background_refresh(force=True)
    if status.get("status") == "cooldown":
        retry_after = int(status.get("retry_after_seconds", 1))
        raise HTTPException(
            status_code=429,
            detail={
                "source": "coinlore",
                "status": "cooldown",
                "message": "Top 10,000 refresh retry is cooling down after a previous failure.",
                "retry_after_seconds": retry_after,
            },
            headers={"Retry-After": str(retry_after)},
        )
    return status


@app.get("/api/v1/coins", tags=["global asset directory"])
def get_global_coin_directory(
    search: str = Query(default="", max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict:
    """Search and paginate the keyless CoinLore global asset catalogue."""
    try:
        return coinlore_adapter.get_directory(search=search, page=page, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except CoinLoreDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "source": "coinlore", "error": str(exc),
            "upstream_status": exc.status_code, "retry_after": exc.retry_after,
            "data_status": "unavailable",
        }, headers=headers) from exc


@app.get("/api/v1/market/bybit/{symbol}", tags=["market data"])
def get_bybit_ticker(symbol: str, category: str = Query(default="spot")) -> dict:
    """Return a Bybit V5 ticker snapshot for a venue-native symbol."""
    try:
        return bybit_adapter.get_ticker(symbol, category)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "bybit") from exc


@app.get("/api/v1/market/kraken/{pair}", tags=["market data"])
def get_kraken_ticker(pair: str) -> dict:
    """Return a Kraken public Spot ticker snapshot using Kraken's pair identifier."""
    try:
        return kraken_adapter.get_ticker(pair)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "kraken") from exc


@app.get("/api/v1/prices/{symbol}", tags=["market data"])
def get_price(symbol: str) -> dict:
    try:
        return binance_adapter.get_price(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/stats/24h/binance/{symbol}", tags=["market data"])
def get_binance_24h_stats(symbol: str) -> dict:
    """Return Binance rolling 24-hour price movement and volume, not live-verified."""
    try:
        return binance_adapter.get_24h_stats(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/last-trade/binance/{symbol}", tags=["market data"])
def get_binance_last_trade(symbol: str, max_age_seconds: int = Query(default=30, ge=1, le=300)) -> dict:
    """Return the latest public Binance trade with event-time freshness verification."""
    try:
        return binance_adapter.get_recent_trade(symbol, max_age_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/last-trade/coinbase/{product_id}", tags=["market data"])
def get_coinbase_last_trade(product_id: str, max_age_seconds: int = Query(default=30, ge=1, le=300)) -> dict:
    """Return the newest public Coinbase trade with event-time freshness verification."""
    try:
        return coinbase_adapter.get_recent_trade(product_id, max_age_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "coinbase") from exc


@app.get("/api/v1/candles/{symbol}", tags=["market data"])
def get_candles(symbol: str, interval: str = Query(default="1m"), limit: int = Query(default=100, ge=1, le=500)) -> dict:
    try:
        return binance_adapter.get_klines(symbol, interval, limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/candles/coinbase/{product_id}", tags=["market data"])
def get_coinbase_candles(
    product_id: str,
    granularity: str = Query(default="ONE_MINUTE"),
    start: int | None = Query(default=None, ge=0),
    end: int | None = Query(default=None, ge=0),
) -> dict:
    """Fetch Coinbase candles. Defaults to the most recent maximum window."""
    seconds = coinbase_adapter.granularities.get(granularity)
    if seconds is None:
        raise HTTPException(status_code=422, detail="Unsupported Coinbase granularity.")
    end_value = end if end is not None else int(datetime.now(timezone.utc).timestamp())
    start_value = start if start is not None else end_value - seconds * 349
    try:
        return coinbase_adapter.get_candles(product_id, granularity, start_value, end_value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "coinbase") from exc


@app.get("/api/v1/candles/bybit/{symbol}", tags=["market data"])
def get_bybit_candles(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=1, le=1000),
    category: str = Query(default="spot"),
) -> dict:
    """Return Bybit Spot venue-native OHLCV candles with explicit source timestamps."""
    if category != "spot":
        raise HTTPException(status_code=422, detail="Only Bybit Spot candles are exposed by this endpoint.")
    try:
        return bybit_adapter.get_klines(symbol, interval, limit, category=category)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "bybit") from exc




@app.get("/api/v1/analysis/multi-timeframe/{symbol}", tags=["analysis"])
def get_multi_timeframe_analysis(
    symbol: str,
    limit: int = Query(default=100, ge=50, le=500),
    require_server_time: bool = False,
) -> dict:
    """Compare separate Binance timeframes, caching candles but refreshing the trade."""
    def load_candle_bundle():
        results = []
        deadline = (
            time.monotonic() + MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS
            if require_server_time else None
        )
        server_time_ms = None
        server_time_error = None
        restricted_error = None
        if require_server_time:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                server_time_error = {
                    "source": "binance", "error": "The multi-timeframe candle bundle deadline expired before server time was fetched.",
                    "upstream_status": None, "retry_after": None,
                }
            else:
                try:
                    server_time_ms = binance_adapter.get_server_time_ms(
                        timeout_seconds=min(binance_adapter.timeout_seconds, remaining)
                    )
                except ExchangeDataError as exc:
                    server_time_error = {
                        "source": "binance", "error": str(exc),
                        "upstream_status": exc.status_code, "retry_after": exc.retry_after,
                    }
                    if exc.status_code in (403, 418, 429, 451):
                        restricted_error = exc

        def append_deadline_row(interval: str, message: str | None = None):
            results.append({
                "timeframe": interval, "exchange": "binance",
                "data_status": "unavailable", "live_verified": False,
                "error": message or (
                    f"Multi-timeframe candle bundle exceeded its "
                    f"{MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS:g}-second deadline."
                ),
                "deadline_exceeded": True,
                "fallback": {
                    "used": False, "from": None, "primary_error": None,
                    "primary_upstream_status": None,
                },
            })

        def append_restricted_row(interval: str, error: ExchangeDataError):
            results.append({
                "timeframe": interval, "exchange": "binance",
                "data_status": "unavailable", "live_verified": False,
                "error": str(error), "upstream_status": error.status_code,
                "retry_after": error.retry_after, "restricted_provider": True,
                "fallback": {
                    "used": False, "from": None, "primary_error": str(error),
                    "primary_upstream_status": error.status_code,
                },
            })

        for interval in ("1h", "4h", "1d"):
            primary_error = None
            if restricted_error is not None:
                append_restricted_row(interval, restricted_error)
                continue
            if deadline is not None and deadline - time.monotonic() <= 0:
                append_deadline_row(interval)
                continue
            try:
                if require_server_time:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        append_deadline_row(interval)
                        continue
                    market = binance_adapter.get_klines(
                        symbol, interval, limit, server_time_ms=server_time_ms,
                        timeout_seconds=min(binance_adapter.timeout_seconds, remaining),
                    )
                else:
                    market = binance_adapter.get_klines(symbol, interval, limit)
                if deadline is not None and time.monotonic() >= deadline:
                    append_deadline_row(interval)
                    continue
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except ExchangeDataError as exc:
                primary_error = exc
                if exc.status_code in (403, 418, 429, 451):
                    restricted_error = exc
                    append_restricted_row(interval, exc)
                    continue
                remaining = deadline - time.monotonic() if deadline is not None else None
                if deadline is not None and remaining <= 0:
                    append_deadline_row(interval, str(exc))
                    continue
                try:
                    if deadline is not None:
                        market = bybit_adapter.get_klines(
                            symbol, interval, limit, category="spot",
                            timeout_seconds=min(bybit_adapter.timeout_seconds, remaining),
                        )
                    else:
                        market = bybit_adapter.get_klines(symbol, interval, limit, category="spot")
                    if deadline is not None and time.monotonic() >= deadline:
                        append_deadline_row(interval)
                        continue
                except ValueError as fallback_value_error:
                    raise HTTPException(status_code=422, detail=str(fallback_value_error)) from fallback_value_error
                except ExchangeDataError as fallback_error:
                    if deadline is not None and time.monotonic() >= deadline:
                        append_deadline_row(interval, str(fallback_error))
                    else:
                        results.append({
                            "timeframe": interval, "exchange": "bybit",
                            "data_status": "unavailable", "live_verified": False,
                            "error": str(fallback_error), "upstream_status": fallback_error.status_code,
                            "retry_after": fallback_error.retry_after,
                            "fallback": {
                                "used": False, "from": "binance",
                                "primary_error": str(primary_error),
                                "primary_upstream_status": primary_error.status_code,
                            },
                        })
                    continue
            try:
                analysis = analyze_candles(market["candles"])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            results.append({
                "timeframe": interval, "exchange": market["exchange"],
                "source": market["source"], "source_url": market["source_url"],
                "source_timestamp": market.get("source_timestamp") or next((candle.get("close_time") for candle in reversed(market["candles"]) if candle.get("is_closed") is True), None),
                "source_timestamp_semantics": "last_completed_candle_close_time",
                "completed_candle_count": sum(1 for candle in market["candles"] if candle.get("is_closed") is True),
                "source_age_ms": market.get("source_age_ms"),
                "received_at": market["received_at"], "candle_count": len(market["candles"]),
                "analysis_candle_count": analysis.get("candle_count"),
                "completed_candles_only": analysis.get("completed_candles_only", False),
                "completion_time_reference": market.get("completion_time_reference"),
                "completion_time_timestamp": market.get("completion_time_timestamp"),
                "timestamp_semantics": market.get("timestamp_semantics"),
                "data_status": market["data_status"], "live_verified": False,
                "analysis": analysis,
                "fallback": {
                    "used": primary_error is not None,
                    "from": "binance" if primary_error is not None else None,
                    "primary_error": str(primary_error) if primary_error is not None else None,
                    "primary_upstream_status": primary_error.status_code if primary_error is not None else None,
                },
            })
        successful = [item for item in results if "analysis" in item]
        if not successful and require_server_time and restricted_error is not None:
            return {
                "results": results, "exchanges": [], "fallback_used": False,
                "server_time_error": server_time_error, "restricted_provider": True,
                "deadline_exceeded": any(item.get("deadline_exceeded") is True for item in results),
            }
        if not successful:
            raise HTTPException(status_code=503, detail={
                "error": "No timeframe data could be retrieved from Binance or Bybit before the bundle deadline.",
                "results": results,
                "deadline_seconds": MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS if require_server_time else None,
            })
        exchanges = sorted({item["exchange"] for item in successful})
        return {
            "results": results,
            "exchanges": exchanges,
            "fallback_used": any(item.get("fallback", {}).get("used") for item in successful),
            "server_time_error": server_time_error,
            "restricted_provider": restricted_error is not None,
            "deadline_exceeded": any(item.get("deadline_exceeded") is True for item in results),
        }

    bundle, cache_status, cache_age = _MULTI_TIMEFRAME_CANDLE_CACHE.get_or_create(
        (symbol.strip().upper(), limit, require_server_time), load_candle_bundle
    )
    results = bundle["results"]
    exchanges = bundle["exchanges"]
    fallback_used = bundle["fallback_used"]
    successful = [item for item in results if "analysis" in item]
    market_observation = None
    market_observation_error = None
    if len(successful) == 3 and exchanges == ["binance"]:
        try:
            # The trade is intentionally fetched on every request; it is never cached with historical candles.
            market_observation = binance_adapter.get_recent_trade(symbol)
        except ExchangeDataError as exc:
            market_observation_error = {
                "exchange": "binance", "error": str(exc),
                "upstream_status": exc.status_code, "retry_after": exc.retry_after,
            }
    else:
        market_observation_error = {
            "error": "A same-venue event-time trade observation is unavailable for these candle sources.",
            "candle_exchanges": exchanges,
        }
    trade_verified = bool(market_observation and market_observation.get("live_verified") is True)
    return {
        "schema_version": "1.0",
        "exchange": exchanges[0] if len(exchanges) == 1 else "mixed" if exchanges else "unavailable",
        "primary_exchange": "binance", "fallback_exchange": "bybit",
        "fallback_used": fallback_used,
        "symbol": symbol.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "candle_cache_status": cache_status,
        "candle_cache_age_seconds": cache_age,
        "market_observation": market_observation,
        "market_observation_error": market_observation_error,
        "server_time_error": bundle.get("server_time_error"),
        "restricted_provider": bundle.get("restricted_provider", False),
        "candle_completion_time_reference": (
            "exchange_server_time" if require_server_time and bundle.get("server_time_error") is None
            else "local_receipt_time" if require_server_time else "not_required"
        ),
        "candle_bundle_deadline_seconds": (
            MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS if require_server_time else None
        ),
        "candle_bundle_deadline_exceeded": bundle.get("deadline_exceeded", False),
        "live_verified": trade_verified,
        "timeframes": results,
        "limitations": [
            "Each timeframe is fetched independently and can have a different receipt time.",
            "Candle analysis may be served from a 15-second process-local cache; original source and receipt timestamps are preserved.",
            "The latest-trade observation is fetched on every request and is never cached with historical candles.",
            "Eligible transient Binance interval failures may be retried on Bybit Spot; HTTP 403/418/429/451 access or rate restrictions are never bypassed through fallback.",
            "No candle series is blended across exchanges. Mixed-venue timeframes must not be treated as one synchronized signal.",
            "A directional homepage signal requires a fresh, event-time-verified trade observation from the same exchange as all three candle windows.",
            "The conditional signal route requires Binance server time to verify Spot candle completion; local-clock fallback is not signal-eligible.",
            "Signal candle collection is bounded by one 12-second aggregate deadline; per-provider calls receive only the remaining time.",
            "Binance HTTP 403/418/429/451 responses stop further venue requests and are not bypassed through Bybit fallback.",
            "Candle data is historical context and is never marked live-verified.",
        ],
    }


@app.get("/api/v1/analysis/signal/{symbol}", tags=["analysis"])
def get_public_market_signal(symbol: str) -> dict:
    """Return bounded three-timeframe conditional research; never place orders."""
    normalized = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,30}", normalized):
        raise HTTPException(status_code=422, detail="Use a valid venue-pair symbol such as BTCUSDT.")
    if not any(normalized.endswith(quote) and len(normalized) > len(quote) for quote in ("USDT", "USDC", "BUSD", "FDUSD", "USD")):
        raise HTTPException(status_code=422, detail="Use a supported quote pair such as BTCUSDT, ETHUSDC or BTCUSD.")
    try:
        market_report = get_multi_timeframe_analysis(
            normalized, limit=100, require_server_time=True
        )
        return build_market_signal_report(normalized, market_report)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


_RESEARCH_SUMMARY_INTERVAL_MS = {
    "1m": 60_000, "3m": 180_000, "5m": 300_000, "15m": 900_000,
    "30m": 1_800_000, "1h": 3_600_000, "2h": 7_200_000,
    "4h": 14_400_000, "6h": 21_600_000, "12h": 43_200_000,
    "1d": 86_400_000,
}


@app.get("/api/v1/research/summary/{symbol}", tags=["AI research"])
def get_research_summary(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=50, le=500),
) -> dict:
    """Return a venue-consistent research snapshot using exchange-clock candle finality."""
    normalized = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,30}", normalized):
        raise HTTPException(status_code=422, detail="Use a valid venue-pair symbol such as BTCUSDT.")
    if not any(normalized.endswith(quote) and len(normalized) > len(quote)
               for quote in ("USDT", "USDC", "BUSD", "FDUSD", "USD")):
        raise HTTPException(status_code=422, detail="Use a supported quote pair such as BTCUSDT or ETHUSDC.")
    interval_ms = _RESEARCH_SUMMARY_INTERVAL_MS.get(interval)
    if interval_ms is None:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported fixed research interval. Supported intervals: {', '.join(_RESEARCH_SUMMARY_INTERVAL_MS)}.",
        )

    cache_key = (normalized, interval, limit)

    def fetch_binance_window():
        server_time_ms = binance_adapter.get_server_time_ms()
        market = binance_adapter.get_klines(normalized, interval, limit, server_time_ms=server_time_ms)
        return market, server_time_ms

    def fetch_bybit_window():
        server_time_ms = bybit_adapter.get_server_time_ms()
        market = bybit_adapter.get_klines(normalized, interval, limit, category="spot")
        return market, server_time_ms

    def load_candle_window():
        try:
            market, _ = fetch_binance_window()
            return {"market": market, "fallback_used": False, "primary_error": None}
        except ValueError:
            raise
        except ExchangeDataError as primary_error:
            try:
                market, _ = fetch_bybit_window()
                return {"market": market, "fallback_used": True, "primary_error": str(primary_error)}
            except ValueError:
                raise
            except ExchangeDataError as fallback_error:
                raise HTTPException(status_code=503, detail={
                    "error": "Neither Binance nor Bybit returned a server-time-verified candle window.",
                    "binance": {"error": str(primary_error), "upstream_status": primary_error.status_code,
                                "retry_after": primary_error.retry_after},
                    "bybit": {"error": str(fallback_error), "upstream_status": fallback_error.status_code,
                              "retry_after": fallback_error.retry_after},
                    "data_status": "unavailable",
                }) from fallback_error

    def validate_window(market, server_time_ms, close_time_inclusive):
        if isinstance(server_time_ms, bool) or not isinstance(server_time_ms, int) or server_time_ms <= 0:
            raise ExchangeDataError("Research exchange server time is missing or invalid.")
        if (market.get("exchange") not in {"binance", "bybit"}
                or market.get("symbol") != normalized
                or market.get("timeframe") != interval):
            raise ExchangeDataError("Research candle venue, symbol or timeframe identity did not match the request.")
        if any(not market.get(field) for field in ("received_at", "source", "source_url", "timestamp_semantics")):
            raise ExchangeDataError("Research candle response is missing required source/receipt metadata.")
        candles = market.get("candles")
        continuity_problem = continuity_error(
            candles, interval_ms, require_close_time=True, close_time_inclusive=close_time_inclusive,
        )
        if continuity_problem:
            raise ExchangeDataError(f"Research candle continuity validation failed: {continuity_problem}")
        ohlc_problem = ohlc_error(candles)
        if ohlc_problem:
            raise ExchangeDataError(f"Research OHLC validation failed: {ohlc_problem}")
        checked_candles = []
        for candle in candles:
            try:
                close_dt = datetime.fromisoformat(candle["close_time"])
                close_ms = epoch_milliseconds(close_dt)
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ExchangeDataError("Research candle has an invalid close-time timestamp.") from exc
            is_closed = close_ms < server_time_ms if close_time_inclusive else close_ms <= server_time_ms
            checked_candles.append({**candle, "is_closed": is_closed})
        completed = [candle for candle in checked_candles if candle["is_closed"] is True]
        if len(completed) < 34:
            raise ExchangeDataError(
                f"Research candle window has insufficient completed history ({len(completed)}; at least 34 required)."
            )
        try:
            latest_close_dt = datetime.fromisoformat(completed[-1]["close_time"])
            latest_close_ms = epoch_milliseconds(latest_close_dt)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ExchangeDataError("Latest completed research candle has an invalid close timestamp.") from exc
        source_age_ms = server_time_ms - latest_close_ms
        max_source_age_ms = interval_ms + 15_000
        if source_age_ms < -5_000 or source_age_ms > max_source_age_ms:
            raise ExchangeDataError(
                f"Latest completed {market['exchange']} candle is stale or future-dated (source age {source_age_ms} ms)."
            )
        try:
            received_at = datetime.fromisoformat(market["received_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ExchangeDataError("Research candle receipt timestamp is invalid.") from exc
        if received_at.utcoffset() is None:
            raise ExchangeDataError("Research candle receipt timestamp has no timezone.")
        receipt_age_ms = int((datetime.now(timezone.utc) - received_at).total_seconds() * 1000)
        if receipt_age_ms < -5_000 or receipt_age_ms > 30_000:
            raise ExchangeDataError(
                f"Research candle receipt is stale or future-dated (receipt age {receipt_age_ms} ms)."
            )
        try:
            analysis = analyze_candles(checked_candles)
        except ValueError as exc:
            raise ExchangeDataError(f"Research indicator calculation failed: {exc}") from exc
        return {
            "candles": candles, "completed": completed, "latest_close_dt": latest_close_dt,
            "source_age_ms": source_age_ms, "max_source_age_ms": max_source_age_ms,
            "receipt_age_ms": receipt_age_ms, "analysis": analysis,
            "window_status": "complete" if len(candles) >= limit else "partial",
        }

    try:
        candle_payload, cache_status, cache_age = _RESEARCH_SUMMARY_CANDLE_CACHE.get_or_create(
            cache_key, load_candle_window,
        )
        market = candle_payload["market"]
        fallback_used = candle_payload["fallback_used"]
        primary_error = candle_payload.get("primary_error")

        try:
            if market.get("exchange") == "binance":
                server_time_ms = binance_adapter.get_server_time_ms()
                close_time_inclusive = True
            elif market.get("exchange") == "bybit":
                server_time_ms = bybit_adapter.get_server_time_ms()
                close_time_inclusive = False
            else:
                raise ExchangeDataError("Research candle window returned an unsupported venue.")
        except ExchangeDataError as clock_error:
            try:
                if market.get("exchange") == "binance":
                    market, server_time_ms = fetch_bybit_window()
                    fallback_used, primary_error, close_time_inclusive = True, str(clock_error), False
                else:
                    market, server_time_ms = fetch_binance_window()
                    fallback_used, primary_error, close_time_inclusive = False, None, True
                cache_status, cache_age = "fresh_fallback", 0.0
            except (ValueError, ExchangeDataError) as fallback_clock_error:
                raise HTTPException(status_code=503, detail={
                    "error": "The cached candle venue clock is unavailable and the alternate venue could not provide a fresh window.",
                    "clock_error": str(clock_error), "fallback_error": str(fallback_clock_error),
                    "data_status": "unavailable",
                }) from fallback_clock_error

        try:
            validated = validate_window(market, server_time_ms, close_time_inclusive)
        except ExchangeDataError as primary_validation_error:
            try:
                if market.get("exchange") == "binance":
                    market, server_time_ms = fetch_bybit_window()
                    fallback_used, primary_error, close_time_inclusive = True, str(primary_validation_error), False
                elif market.get("exchange") == "bybit":
                    market, server_time_ms = fetch_binance_window()
                    fallback_used, primary_error, close_time_inclusive = False, None, True
                else:
                    raise primary_validation_error
                validated = validate_window(market, server_time_ms, close_time_inclusive)
                cache_status, cache_age = "fresh_fallback", 0.0
            except (ValueError, ExchangeDataError) as fallback_validation_error:
                raise HTTPException(status_code=503, detail={
                    "error": "Both venue candle windows failed integrity/freshness validation.",
                    "primary_error": str(primary_validation_error),
                    "fallback_error": str(fallback_validation_error),
                    "data_status": "unavailable",
                }) from fallback_validation_error

        if cache_status == "fresh_fallback":
            _RESEARCH_SUMMARY_CANDLE_CACHE.set(
                cache_key, {"market": market, "fallback_used": fallback_used, "primary_error": primary_error},
            )

        candles = validated["candles"]
        completed = validated["completed"]
        latest_close_dt = validated["latest_close_dt"]
        analysis = validated["analysis"]
        source_age_ms = validated["source_age_ms"]
        max_source_age_ms = validated["max_source_age_ms"]
        receipt_age_ms = validated["receipt_age_ms"]
        window_status = validated["window_status"]

        trade = None
        trade_error = None
        trade_adapter = binance_adapter if market["exchange"] == "binance" else bybit_adapter
        try:
            trade = trade_adapter.get_recent_trade(normalized)
        except ExchangeDataError as exc:
            trade_error = {
                "source": market["exchange"], "error": str(exc),
                "upstream_status": exc.status_code, "retry_after": exc.retry_after,
            }

        generated_at = datetime.now(timezone.utc).isoformat()
        return {
            "schema_version": "1.0",
            "report_type": "market_research_summary",
            "generated_at": generated_at,
            "request": {
                "exchange": market["exchange"], "symbol": market["symbol"],
                "timeframe": interval, "requested_candles": limit,
                "primary_exchange": "binance", "fallback_used": fallback_used,
                "fallback_reason": primary_error if fallback_used else None,
                "candle_cache_status": cache_status, "candle_cache_age_seconds": cache_age,
            },
            "market_observation": trade,
            "candle_window": {
                "exchange": market["exchange"], "symbol": normalized,
                "timeframe": market["timeframe"], "source": market["source"],
                "source_url": market["source_url"],
                "source_timestamp": latest_close_dt.isoformat(),
                "source_timestamp_semantics": "last_completed_candle_close_time",
                "latest_completed_candle_close_time": latest_close_dt.isoformat(),
                "completion_time_reference": "exchange_server_time",
                "completion_time_timestamp": datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
                "source_age_ms": source_age_ms, "max_source_age_ms": max_source_age_ms,
                "received_at": market["received_at"], "receipt_age_ms": receipt_age_ms,
                "max_receipt_age_ms": 30_000,
                "candle_count": len(candles), "completed_candle_count": len(completed),
                "analysis_candle_count": analysis.get("candle_count"),
                "completed_candles_only": analysis.get("completed_candles_only", False),
                "candle_continuity": "verified",
                "first_candle_open": candles[0]["open_time"], "last_candle_open": candles[-1]["open_time"],
                "timestamp_semantics": market["timestamp_semantics"],
                "data_status": "completed_candle_analysis" if window_status == "complete" else "partial_candle_window",
                "freshness": {
                    "status": "fresh" if window_status == "complete" else "partial",
                    "source_age_ms": source_age_ms, "max_source_age_ms": max_source_age_ms,
                    "receipt_age_ms": receipt_age_ms, "max_receipt_age_ms": 30_000,
                },
                "live_verified": False,
                "fallback": {
                    "used": fallback_used, "from": "binance" if fallback_used else None,
                    "reason": primary_error if fallback_used else None,
                },
            },
            "technical_analysis": analysis,
            "data_quality": {
                "recent_trade_live_verified": bool(trade and trade.get("live_verified")),
                "recent_trade_error": trade_error, "candle_live_verified": False,
                "candle_integrity_verified": True,
                "status": (
                    "completed_candles_verified_recent_trade_verified"
                    if trade and trade.get("live_verified")
                    else "completed_candles_verified_recent_trade_unverified"
                ),
            },
            "limitations": [
                "Candle finality is revalidated against the selected venue exchange server time on every response, including cache hits.",
                "Indicators use contiguous completed historical OHLCV candles; candle data is not latest-trade verification.",
                "The candle cache is process-local; server time, candle finality and receipt freshness are rechecked for every response.",
                "A recent trade is fetched on every request from the same venue as the candle window and is marked verified only when its exchange event timestamp is fresh.",
                "Binance Spot is primary; Bybit Spot is a separately attributed fallback. Venue data is never mixed within one report.",
                "This per-symbol endpoint is on demand; the separate GitHub Actions publisher stores the hourly multi-market report and history.",
                "Indicators are descriptive and are not predictions or trading instructions.",
            ],
        }
    except ValueError as exc:
        raise HTTPException(status_code=502, detail={"error": str(exc), "data_status": "invalid_provider_data"}) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "research market-data provider") from exc


@app.get("/assistant/market/{symbol}", response_class=HTMLResponse, tags=["AI research"])
def assistant_market_snapshot(
    symbol: str,
    interval: str = Query(default="15m"),
    limit: int = Query(default=100, ge=50, le=500),
) -> HTMLResponse:
    """Serve the live research snapshot as readable HTML for browser-based AI clients."""
    snapshot = get_research_summary(symbol, interval, limit)
    serialized = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    safe_script_json = (serialized.replace("&", "\\u0026")
                        .replace("<", "\\u003c")
                        .replace(">", "\\u003e"))
    visible_json = html.escape(json.dumps(snapshot, ensure_ascii=False, indent=2))
    exchange_label = str(snapshot["request"].get("exchange", "unknown")).upper()
    title = html.escape(f"{snapshot['request']['symbol']} {exchange_label} market snapshot")
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{title}</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;background:#10151d;color:#edf2f7}}
h1{{font-size:1.5rem}}.meta{{color:#aab6c5}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#182230;border:1px solid #354255;border-radius:8px;padding:1rem;font:13px/1.5 ui-monospace,monospace}}
</style>
</head>
<body>
<h1>{title}</h1>
<p class="meta">On-demand {html.escape(exchange_label)} Spot research snapshot · Generated {html.escape(snapshot['generated_at'])} · Historical candles are not live-trade verification.</p>
<pre id="market-snapshot-readable">{visible_json}</pre>
<script type="application/json" id="market-snapshot-json">{safe_script_json}</script>
</body>
</html>"""
    return HTMLResponse(
        content=page,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Robots-Tag": "noindex, nofollow",
        },
    )


def _get_binance_analysis_payload(
    symbol: str, interval: str, limit: int, *, server_time_ms: int | None = None
):
    """Shared short-lived candle cache; callers revalidate finality for each response."""
    def load_candles():
        if server_time_ms is None:
            market = binance_adapter.get_klines(symbol, interval, limit)
        else:
            market = binance_adapter.get_klines(
                symbol, interval, limit, server_time_ms=server_time_ms
            )
        # The strict single-timeframe route validates continuity, OHLCV and
        # server-time finality before calculating indicators. Avoid an early
        # calculation on unvalidated provider data. The legacy analyst consumer
        # still computes its cached analysis when no exchange clock is supplied.
        analysis = None
        if server_time_ms is None:
            try:
                analysis = analyze_candles(market["candles"])
            except (ValueError, TypeError, KeyError) as exc:
                raise ExchangeDataError(
                    f"Binance returned insufficient or invalid candle history: {exc}"
                ) from exc
        return {"market": market, "analysis": analysis}

    # The server-clocked route calculates indicators only after its own
    # finality/continuity checks. Keep that raw payload separate from analyst
    # cache entries, which still require a precomputed analysis object.
    cache_key = (symbol.strip().upper(), interval, limit, server_time_ms is None)
    return _BINANCE_ANALYSIS_CACHE.get_or_create(cache_key, load_candles)


@app.get("/api/v1/analysis/binance/{symbol}", tags=["analysis"])
def get_binance_analysis(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=50, le=500),
) -> dict:
    """Calculate deterministic indicators from contiguous candles closed by Binance server time.

    This endpoint returns historical analysis; it is not live-trade verified.
    """
    try:
        normalized = symbol.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized):
            raise ValueError("symbol must be a valid Binance trading pair.")
        interval_ms = _BINANCE_ANALYSIS_INTERVAL_MS.get(interval)
        if interval_ms is None:
            supported = ", ".join(_BINANCE_ANALYSIS_INTERVAL_MS)
            raise ValueError(
                f"Technical Analysis requires a fixed-length Binance interval. Supported: {supported}."
            )

        # Query the exchange clock first. If Binance restricts access, do not
        # proceed to the kline endpoint or serve a cache without fresh finality.
        server_time_ms = binance_adapter.get_server_time_ms()
        if (
            isinstance(server_time_ms, bool)
            or not isinstance(server_time_ms, int)
            or server_time_ms <= 0
        ):
            raise ExchangeDataError("Binance server time was unavailable or invalid.")

        try:
            payload, cache_status, cache_age = _get_binance_analysis_payload(
                normalized, interval, limit, server_time_ms=server_time_ms
            )
        except ValueError as exc:
            raise ExchangeDataError(
                f"Binance candle analysis could not be computed: {exc}"
            ) from exc

        market = payload.get("market") if isinstance(payload, dict) else None
        if not isinstance(market, dict):
            raise ExchangeDataError("Binance returned an invalid candle response object.")
        if market.get("exchange") != "binance" or market.get("symbol") != normalized:
            raise ExchangeDataError("Binance returned a mismatched exchange or symbol.")
        if market.get("timeframe") != interval:
            raise ExchangeDataError("Binance returned candles for a different timeframe.")

        candles = market.get("candles")
        continuity_problem = continuity_error(
            candles, interval_ms, require_close_time=True, close_time_inclusive=True
        )
        if continuity_problem:
            raise ExchangeDataError(
                f"Binance candle continuity validation failed: {continuity_problem}"
            )
        ohlc_problem = ohlc_error(candles)
        if ohlc_problem:
            raise ExchangeDataError(f"Binance OHLC validation failed: {ohlc_problem}")

        checked_candles = []
        for candle in candles:
            close_dt = datetime.fromisoformat(candle["close_time"])
            close_ms = epoch_milliseconds(close_dt)
            checked_candles.append({**candle, "is_closed": close_ms < server_time_ms})
        completed = [candle for candle in checked_candles if candle["is_closed"] is True]
        if len(completed) < 34:
            raise ExchangeDataError(
                f"Binance returned only {len(completed)} completed candles; at least 34 are required."
            )

        latest_completed = completed[-1]
        latest_close_dt = datetime.fromisoformat(latest_completed["close_time"])
        latest_close_ms = epoch_milliseconds(latest_close_dt)
        source_age_ms = server_time_ms - latest_close_ms
        max_source_age_ms = interval_ms + ANALYSIS_SOURCE_MAX_EXTRA_AGE_MS
        if source_age_ms < 0 or source_age_ms > max_source_age_ms:
            raise ExchangeDataError(
                f"The latest completed Binance candle is stale (source age {source_age_ms} ms)."
            )

        try:
            received_dt = datetime.fromisoformat(market["received_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ExchangeDataError("Binance candle receipt timestamp is missing or invalid.") from exc
        if received_dt.utcoffset() is None:
            raise ExchangeDataError("Binance candle receipt timestamp has no timezone.")
        receipt_age_ms = int((datetime.now(timezone.utc) - received_dt).total_seconds() * 1000)
        if receipt_age_ms < -5_000 or receipt_age_ms > ANALYSIS_MAX_RECEIPT_AGE_MS:
            raise ExchangeDataError(
                f"Binance candle receipt is stale or future-dated (receipt age {receipt_age_ms} ms)."
            )

        try:
            analysis = analyze_candles(checked_candles)
        except ValueError as exc:
            raise ExchangeDataError(
                f"Completed Binance candle analysis failed: {exc}"
            ) from exc

        server_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat()
        latest_close_time = latest_close_dt.isoformat()
        window_status = "complete" if len(checked_candles) >= limit else "partial"
        return {
            "exchange": market["exchange"], "symbol": market["symbol"],
            "timeframe": market["timeframe"], "source": market["source"],
            "source_url": market["source_url"], "received_at": market["received_at"],
            "source_timestamp": latest_close_time,
            "source_timestamp_semantics": "last_completed_candle_close_time",
            "latest_completed_candle_close_time": latest_close_time,
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": server_time,
            "completed_candles_only": True,
            "candle_continuity": "verified",
            "data_status": (
                "completed_candle_analysis"
                if window_status == "complete"
                else "partial_candle_window"
            ),
            "candle_window_status": window_status,
            "live_verified": False,
            "input_candles": len(checked_candles),
            "completed_candles": len(completed),
            "requested_candles": limit,
            "analysis": analysis,
            "freshness": {
                "status": "fresh" if window_status == "complete" else "partial",
                "source_age_ms": source_age_ms,
                "max_source_age_ms": max_source_age_ms,
                "receipt_age_ms": receipt_age_ms,
                "max_receipt_age_ms": ANALYSIS_MAX_RECEIPT_AGE_MS,
            },
            "candle_cache_status": cache_status,
            "candle_cache_age_seconds": cache_age,
            "limitations": [
                "Indicators use only completed, contiguous Binance Spot candles; the still-forming candle is excluded.",
                "Candle finality is revalidated against Binance server time on every response, including cache hits.",
                "The candle cache is process-local and short-lived; source and receipt timestamps are preserved.",
                "This is historical technical analysis, not a latest-trade verification, prediction or trading recommendation.",
            ],
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


def _analyst_quote_and_base(symbol: str):
    for quote in ("USDT", "USDC", "BUSD", "FDUSD", "USD"):
        if symbol.endswith(quote) and len(symbol) > len(quote):
            base = symbol[:-len(quote)]
            return ("BTC" if base == "XBT" else base), quote
    return None, None


def _load_analyst_timeframe(symbol: str, interval: str) -> dict:
    try:
        payload, cache_status, cache_age = _get_binance_analysis_payload(
            symbol, interval, ANALYST_CANDLE_LIMIT
        )
        market = payload["market"]
        analysis = payload["analysis"]
        candles = market.get("candles") if isinstance(market.get("candles"), list) else []
        completed = [
            candle for candle in candles
            if isinstance(candle, dict) and candle.get("is_closed") is True
        ]
        latest_completed = completed[-1] if completed else None
        latest_close_time = latest_completed.get("close_time") if latest_completed else None
        return {
            "timeframe": interval,
            "exchange": market.get("exchange", "binance"),
            "symbol": market.get("symbol", symbol),
            "data_status": market["data_status"],
            "source": market["source"],
            "source_url": market.get("source_url"),
            "source_timestamp": latest_close_time,
            "source_timestamp_semantics": "last_completed_candle_close_time_ms",
            "latest_completed_candle_close_time": latest_close_time,
            "completed_candles_only": bool(analysis.get("completed_candles_only", False)),
            "received_at": market["received_at"],
            "analysis_candle_count": analysis.get("sample_size", 0),
            "analysis": analysis,
            "candle_cache_status": cache_status,
            "candle_cache_age_seconds": cache_age,
        }
    except (ValueError, ExchangeDataError) as exc:
        return {
            "timeframe": interval,
            "exchange": "binance",
            "symbol": symbol,
            "data_status": "unavailable",
            "source": "Binance Spot OHLCV",
            "source_url": None,
            "source_timestamp": None,
            "source_timestamp_semantics": "last_completed_candle_close_time_ms",
            "latest_completed_candle_close_time": None,
            "completed_candles_only": False,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "analysis_candle_count": 0,
            "analysis": None,
            "error": str(exc),
        }


def _load_analyst_trade(exchange: str, symbol: str, quote_currency: str, adapter, request_symbol: str) -> dict:
    try:
        observation = adapter.get_recent_trade(request_symbol, ANALYST_MAX_TRADE_AGE_SECONDS)
        return {**observation, "quote_currency": quote_currency}
    except (ValueError, ExchangeDataError) as exc:
        return {
            "exchange": exchange,
            "symbol": request_symbol,
            "quote_currency": quote_currency,
            "data_status": "unavailable",
            "live_verified": False,
            "source_timestamp": None,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "error": str(exc),
        }


@app.get("/api/v1/analysis/analyst/{symbol}", tags=["analysis"])
def get_five_timeframe_analyst_report(symbol: str) -> dict:
    """Return a bounded, private-only five-timeframe research report; never place orders."""
    if os.getenv("APP_ACCESS_MODE", "public").strip().lower() != "private":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "analyst_api_requires_private_mode",
                "message": "The five-timeframe analyst API is available only when APP_ACCESS_MODE=private.",
            },
        )
    normalized = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{3,30}", normalized):
        raise HTTPException(status_code=422, detail="Use a valid venue-pair symbol such as BTCUSDT.")
    base_asset, quote_currency = _analyst_quote_and_base(normalized)
    if not base_asset or not quote_currency:
        raise HTTPException(
            status_code=422,
            detail="The analyst API requires a supported quote suffix: USDT, USDC, BUSD, FDUSD or USD.",
        )

    candle_futures = {
        interval: _ANALYST_FETCH_EXECUTOR.submit(_load_analyst_timeframe, normalized, interval)
        for interval in TIMEFRAMES
    }
    trade_symbols = {"binance": normalized, "bybit": normalized}
    trade_futures = {
        "binance": _ANALYST_FETCH_EXECUTOR.submit(
            _load_analyst_trade, "binance", normalized, quote_currency, binance_adapter, normalized
        ),
        "bybit": _ANALYST_FETCH_EXECUTOR.submit(
            _load_analyst_trade, "bybit", normalized, quote_currency, bybit_adapter, normalized
        ),
    }
    # Coinbase USD products are not quote-compatible with USDT/BUSD/FDUSD pairs.
    if quote_currency == "USD":
        coinbase_product = f"{base_asset}-USD"
        trade_symbols["coinbase"] = coinbase_product
        trade_futures["coinbase"] = _ANALYST_FETCH_EXECUTOR.submit(
            _load_analyst_trade, "coinbase", coinbase_product, "USD", coinbase_adapter, coinbase_product
        )

    timeframe_rows = []
    for interval in TIMEFRAMES:
        try:
            timeframe_rows.append(candle_futures[interval].result(timeout=8))
        except FutureTimeoutError:
            timeframe_rows.append({
                "timeframe": interval, "exchange": "binance", "symbol": normalized,
                "data_status": "unavailable", "source": "Binance Spot OHLCV",
                "source_url": None, "source_timestamp": None,
                "source_timestamp_semantics": "last_completed_candle_close_time_ms",
                "latest_completed_candle_close_time": None, "completed_candles_only": False,
                "received_at": datetime.now(timezone.utc).isoformat(),
                "analysis_candle_count": 0, "analysis": None,
                "error": "Timed out while loading the bounded candle window.",
            })

    observations = []
    for exchange, future in trade_futures.items():
        try:
            observations.append(future.result(timeout=8))
        except FutureTimeoutError:
            observations.append({
                "exchange": exchange,
                "symbol": trade_symbols[exchange],
                "quote_currency": quote_currency,
                "data_status": "unavailable",
                "live_verified": False,
                "source_timestamp": None,
                "received_at": datetime.now(timezone.utc).isoformat(),
                "error": "Timed out while fetching the recent trade observation.",
            })

    generated_at = datetime.now(timezone.utc).isoformat()
    report = build_analyst_report(
        normalized,
        timeframe_rows,
        observations,
        candle_quote_currency=quote_currency,
        generated_at=generated_at,
        max_event_skew_seconds=ANALYST_MAX_EVENT_SKEW_SECONDS,
        max_trade_age_seconds=ANALYST_MAX_TRADE_AGE_SECONDS,
    )
    report["api_contract"] = {
        "endpoint": "/api/v1/analysis/analyst/{symbol}",
        "access": "private_mode_only",
        "timeframes": list(TIMEFRAMES),
        "candle_source": "Binance Spot OHLCV",
        "product_type": "spot",
        "candle_limit": ANALYST_CANDLE_LIMIT,
        "candle_cache_ttl_seconds": ANALYSIS_CANDLE_CACHE_TTL_SECONDS,
        "trade_observations": list(trade_futures),
        "max_trade_age_seconds": ANALYST_MAX_TRADE_AGE_SECONDS,
        "max_event_skew_seconds": ANALYST_MAX_EVENT_SKEW_SECONDS,
        "execution_enabled": False,
    }
    return report


@app.get("/api/v1/ops/request-budgets", tags=["operations"])
def get_request_budget_metrics(request: Request):
    """Expose process-local budget counters only when the service is in private mode."""
    if os.getenv("APP_ACCESS_MODE", "public").strip().lower() != "private":
        raise HTTPException(status_code=404, detail="Not found.")
    middleware = _find_request_budget_middleware(request.app)
    if middleware is None:
        raise HTTPException(status_code=503, detail="Request budget metrics are unavailable.")
    return JSONResponse(
        content=middleware.snapshot(),
        headers={"Cache-Control": "no-store"},
    )
