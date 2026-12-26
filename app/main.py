"""Versioned API and responsive web application."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from datetime import datetime, timedelta, timezone
from pathlib import Path
import html
import json
import os
import re
import threading
import time

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.analysis.indicators import analyze_candles
from app.analysis.candles import continuity_error, ohlc_error, parse_utc_time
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
from app.provider_data_use import is_provider_cleared, provider_clearance_report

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
# Public Bybit data is disabled by default until provider terms and the
# hosting jurisdiction have been explicitly cleared for this deployment.
BYBIT_DATA_ACCESS_ENABLED = os.getenv("BYBIT_DATA_ACCESS_ENABLED", "false").strip().lower() in {
    "1", "true", "yes", "on",
}
# Coinbase Market Data Terms expressly restrict AI-technology use absent written consent.
COINBASE_DATA_ACCESS_ENABLED = os.getenv("COINBASE_DATA_ACCESS_ENABLED", "false").strip().lower() in {
    "1", "true", "yes", "on",
}
# Binance Market Data Terms (updated 2026-12-04) section 4.3 separately
# restricts hosting of datasets and derivative real-time/historical feeds.
# Keep every Binance data route disabled until written clarification/permission
# covers this hosted, ChatGPT-assisted research use.
BINANCE_DATA_ACCESS_ENABLED = os.getenv("BINANCE_DATA_ACCESS_ENABLED", "false").strip().lower() in {
    "1", "true", "yes", "on",
}
coinpaprika_adapter = CoinPaprikaAdapter()
coinlore_adapter = CoinLoreAdapter()


@app.middleware("http")
async def provider_data_use_response_gate(request: Request, call_next):
    """Block provider-backed routes and cache hits without explicit data-use clearance."""
    path = request.url.path
    required = None

    if path == "/api/v1/coins/top-market-cap":
        # This route can return either CoinPaprika primary data or CoinLore fallback data.
        required = ("coinpaprika", "coinlore")
    elif path.startswith("/api/v1/coin-comparison/"):
        required = ("coinlore", "binance")
    elif path.startswith("/api/v1/coins/resolve"):
        required = ("coinpaprika", "coinlore")
    elif path.startswith((
        "/api/v1/coin-research/",
        "/api/v1/coins/top-market-cap-10000",
        "/api/v1/coins/top-market-cap-1000",
    )) or path == "/api/v1/coins":
        required = ("coinlore",)
    elif path.startswith("/api/v1/research/binance-futures/"):
        required = ("binance_futures",)
    elif path.startswith((
        "/api/v1/analysis/multi-timeframe/",
        "/api/v1/analysis/signal/",
        "/api/v1/research/summary/",
        "/api/v1/research/hourly/",
        "/assistant/market/",
    )):
        # These endpoints may return cached data from either venue. Require
        # clearance for both possible sources; one cleared source must not
        # authorize a cache entry created from the other source.
        required = ("binance", "bybit")
    elif path.startswith("/api/v1/analysis/analyst/"):
        sources = ["binance"]
        if BYBIT_DATA_ACCESS_ENABLED:
            sources.append("bybit")
        if COINBASE_DATA_ACCESS_ENABLED:
            sources.append("coinbase")
        required = tuple(sources)
    elif path.startswith("/api/v1/analysis/binance/"):
        required = ("binance",)
    elif path.startswith("/api/v1/market/bybit/") or path.startswith("/api/v1/candles/bybit/"):
        required = ("bybit",)
    elif path.startswith("/api/v1/market/kraken/"):
        required = ("kraken",)
    elif path.startswith("/api/v1/last-trade/coinbase/") or path.startswith("/api/v1/candles/coinbase/"):
        required = ("coinbase",)
    elif path.startswith((
        "/api/v1/prices/",
        "/api/v1/stats/24h/binance/",
        "/api/v1/last-trade/binance/",
        "/api/v1/candles/",
    )):
        required = ("binance",)

    if required and not all(is_provider_cleared(provider) for provider in required):
        states = provider_clearance_report()
        return JSONResponse(
            status_code=451,
            content={
                "error": "provider_data_use_not_cleared",
                "message": "This endpoint is blocked until every provider that may contribute data has documented clearance for this hosted use.",
                "providers": list(required),
                "clearance": {provider: states[provider] for provider in required},
                "data_status": "blocked_by_policy",
                "upstream_request_made": False,
            },
            headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
        )
    return await call_next(request)


def _require_binance_data_access(source: str = "binance") -> None:
    """Fail closed unless the owner has explicitly enabled provider-cleared Binance data."""
    if not BINANCE_DATA_ACCESS_ENABLED:
        raise HTTPException(
            status_code=503,
            detail={
                "source": source,
                "error": "Binance market-data access is disabled pending written clarification for hosted and AI-assisted use.",
                "data_status": "unavailable",
                "provider_access_enabled": False,
                "policy_gate": "provider_terms_review",
                "terms_url": "https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf",
            },
        )
_ANALYST_FETCH_EXECUTOR = ThreadPoolExecutor(max_workers=24)
ANALYST_CANDLE_LIMIT = 250
ANALYST_MAX_TRADE_AGE_SECONDS = 30
ANALYST_MAX_EVENT_SKEW_SECONDS = 5
ANALYSIS_CANDLE_CACHE_TTL_SECONDS = 15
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
        451 if exc.status_code == 451
        else 403 if exc.status_code == 403
        else exc.status_code if exc.status_code in (418, 429)
        else 503 if exc.status_code in (500, 502, 503, 504)
        else 502
    )
    return HTTPException(
        status_code=status_code,
        detail={
            "source": source, "error": str(exc),
            "upstream_status": exc.status_code,
            "upstream_detail": exc.response_detail,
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


def _research_cache_freshness(market: dict, cache_age_seconds: float, interval_ms: int) -> dict:
    """Account for elapsed process-cache time before returning time-sensitive candles."""
    if (
        isinstance(cache_age_seconds, bool)
        or not isinstance(cache_age_seconds, (int, float))
        or cache_age_seconds < 0
        or not isinstance(market, dict)
    ):
        return {"fresh": False, "reason": "The candle cache age or market payload is invalid."}
    cache_age_ms = int(round(cache_age_seconds * 1000))
    raw_candle_age = market.get("latest_completed_candle_age_ms")
    if isinstance(raw_candle_age, bool) or not isinstance(raw_candle_age, int):
        return {"fresh": False, "reason": "The latest completed candle age is missing or invalid."}
    candle_age_ms = raw_candle_age + cache_age_ms
    if not -5_000 <= candle_age_ms <= interval_ms + 15_000:
        return {
            "fresh": False, "cache_age_ms": cache_age_ms,
            "candle_age_ms": candle_age_ms,
            "reason": "The latest completed candle became stale while held in the process cache.",
        }
    source_age_ms = market.get("source_age_ms")
    if market.get("exchange") == "bybit":
        if isinstance(source_age_ms, bool) or not isinstance(source_age_ms, int):
            return {
                "fresh": False, "cache_age_ms": cache_age_ms,
                "candle_age_ms": candle_age_ms,
                "reason": "Bybit exchange-server timestamp age is missing or invalid.",
            }
        source_age_ms += cache_age_ms
        if not -5_000 <= source_age_ms <= 30_000:
            return {
                "fresh": False, "cache_age_ms": cache_age_ms,
                "candle_age_ms": candle_age_ms, "source_age_ms": source_age_ms,
                "reason": "Bybit exchange-server timestamp became stale while held in the process cache.",
            }
    return {
        "fresh": True, "cache_age_ms": cache_age_ms,
        "candle_age_ms": candle_age_ms,
        "source_age_ms": source_age_ms,
    }


HOURLY_RESEARCH_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
HOURLY_RESEARCH_CANDLES = 100
HOURLY_RESEARCH_SCAN_DEADLINE_SECONDS = 120.0
_hourly_research_lock = threading.Lock()
HOURLY_RESEARCH_LOCK_WAIT_SECONDS = 5.0
_hourly_research_cache: dict = {"cached_at": 0.0, "report": None}
_hourly_research_history: list[dict] = []
_hourly_force_refresh_cooldown_seconds = 300
_hourly_force_refresh_last_started_at: dict[str, float] = {}


def _hourly_research_history_entry(report: dict) -> dict:
    return {
        "generated_at": report["generated_at"],
        "status": report["status"],
        "symbols_completed": len(report["reports"]),
        "symbols_failed": len(report["errors"]),
        "symbols": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "exchange": item.get("request", {}).get("exchange"),
                "latest_close": item.get("technical_analysis", {}).get("latest_close"),
                "trend": item.get("technical_analysis", {}).get("trend"),
                "rsi_14": item.get("technical_analysis", {}).get("rsi_14"),
                "recent_trade_live_verified": item.get("data_quality", {}).get("recent_trade_live_verified", False),
            }
            for item in report["reports"]
        ],
    }


def _hourly_trade_event_is_fresh(item: dict, now: datetime | None = None) -> bool:
    """Independently verify same-symbol, same-venue event-time freshness."""
    if not isinstance(item, dict):
        return False
    request_info = item.get("request")
    quality = item.get("data_quality")
    trade = item.get("market_observation")
    candles = item.get("candle_window")
    if (
        not isinstance(request_info, dict)
        or not isinstance(quality, dict)
        or quality.get("recent_trade_live_verified") is not True
        or not isinstance(trade, dict)
        or not isinstance(candles, dict)
    ):
        return False
    symbol = request_info.get("symbol")
    if (
        symbol not in HOURLY_RESEARCH_SYMBOLS
        or trade.get("live_verified") is not True
        or trade.get("data_status") != "verified_recent_trade"
        or trade.get("symbol") != symbol
        or trade.get("exchange") != candles.get("exchange")
        or request_info.get("exchange") != candles.get("exchange")
    ):
        return False
    event_time = parse_utc_time(trade.get("source_timestamp"))
    received_time = parse_utc_time(trade.get("received_at"))
    if event_time is None or received_time is None:
        return False
    current_time = now or datetime.now(timezone.utc)
    age_ms = (current_time - event_time).total_seconds() * 1000
    receipt_age_ms = (current_time - received_time).total_seconds() * 1000
    if not -5_000 <= age_ms <= 30_000 or receipt_age_ms < -5_000:
        return False
    freshness = trade.get("freshness")
    if isinstance(freshness, dict):
        declared_age = freshness.get("age_ms")
        max_age = freshness.get("max_age_ms")
    else:
        declared_age = trade.get("source_age_ms")
        max_age = 30_000
    if (
        isinstance(declared_age, bool) or not isinstance(declared_age, (int, float))
        or isinstance(max_age, bool) or not isinstance(max_age, int)
        or not 1 <= max_age <= 30_000
        or not -5_000 <= age_ms <= max_age
        or abs((received_time - event_time).total_seconds() * 1000 - declared_age) > 2_000
    ):
        return False
    try:
        price = float(trade.get("price"))
        size = float(trade.get("size"))
    except (TypeError, ValueError, OverflowError):
        return False
    return (
        price > 0 and size > 0
        and price < float("inf") and size < float("inf")
    )


def _hourly_cached_report_has_fresh_trade_events(report: dict) -> bool:
    """Fail closed on incomplete cached reports and expired same-venue trade events."""
    if not isinstance(report, dict):
        return False
    status = report.get("status")
    if status not in {"completed", "partial", "unavailable"}:
        return False
    reports = report.get("reports")
    errors = report.get("errors")
    if not isinstance(reports, list) or not isinstance(errors, list):
        return False

    expected_symbols = set(HOURLY_RESEARCH_SYMBOLS)
    seen_symbols = set()
    if status == "completed" and (
        len(reports) != len(HOURLY_RESEARCH_SYMBOLS) or errors
    ):
        return False

    now = datetime.now(timezone.utc)
    for item in reports:
        if not isinstance(item, dict):
            return False
        request_info = item.get("request")
        if not isinstance(request_info, dict):
            return False
        symbol = request_info.get("symbol")
        if symbol not in expected_symbols or symbol in seen_symbols:
            return False
        seen_symbols.add(symbol)
        quality = item.get("data_quality")
        is_claimed_fresh = (
            isinstance(quality, dict)
            and quality.get("recent_trade_live_verified") is True
        )
        if status == "completed" and not is_claimed_fresh:
            return False
        if is_claimed_fresh and not _hourly_trade_event_is_fresh(item, now):
            return False

    if status == "completed":
        return seen_symbols == expected_symbols
    return True

def _generate_hourly_research_snapshot() -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    scan_started = time.monotonic()
    reports, errors = [], []
    for symbol_index, symbol in enumerate(HOURLY_RESEARCH_SYMBOLS):
        if time.monotonic() - scan_started >= HOURLY_RESEARCH_SCAN_DEADLINE_SECONDS:
            for pending_symbol in HOURLY_RESEARCH_SYMBOLS[symbol_index:]:
                errors.append({
                    "symbol": pending_symbol,
                    "error": "Hourly research scan deadline exceeded before this symbol was attempted.",
                    "data_status": "unavailable",
                    "failure_class": "scan_deadline_exceeded",
                    "retryable": True,
                    "scan_deadline_seconds": HOURLY_RESEARCH_SCAN_DEADLINE_SECONDS,
                })
            break
        try:
            summary = get_research_summary(
                symbol, interval="1h", limit=HOURLY_RESEARCH_CANDLES,
            )
            request_info = summary.get("request") if isinstance(summary, dict) else None
            if not isinstance(request_info, dict) or request_info.get("symbol") != symbol:
                raise HTTPException(
                    status_code=502,
                    detail={
                        "error": "Research API returned a mismatched or missing symbol identity.",
                        "data_status": "unavailable",
                    },
                )
            reports.append(summary)
        except HTTPException as exc:
            detail = exc.detail
            message = detail.get("error", str(detail)) if isinstance(detail, dict) else str(detail)
            errors.append({
                "symbol": symbol, "error": message,
                "details": detail if isinstance(detail, dict) else None,
                "retry_after": exc.headers.get("Retry-After") if exc.headers else None,
                "data_status": "unavailable",
            })
        except Exception as exc:
            errors.append({
                "symbol": symbol,
                "error": f"{type(exc).__name__}: {str(exc)[:500]}",
                "data_status": "unavailable",
            })
    elapsed_seconds = round(time.monotonic() - scan_started, 3)
    generated_at = datetime.now(timezone.utc).isoformat()
    # Keep last-good timestamps visible across a new total outage. These are
    # historical success timestamps, not an assertion that the current attempt worked.
    previous_successful_scan_at = next(
        (
            entry.get("generated_at")
            for entry in reversed(_hourly_research_history)
            if isinstance(entry, dict)
            and isinstance(entry.get("symbols_completed"), int)
            and not isinstance(entry.get("symbols_completed"), bool)
            and entry.get("symbols_completed", 0) > 0
            and parse_utc_time(entry.get("generated_at")) is not None
        ),
        None,
    )
    previous_complete_scan_at = next(
        (
            entry.get("generated_at")
            for entry in reversed(_hourly_research_history)
            if isinstance(entry, dict)
            and entry.get("status") == "completed"
            and parse_utc_time(entry.get("generated_at")) is not None
        ),
        None,
    )
    freshness_checked_at = datetime.now(timezone.utc)
    fresh_symbols = {
        item.get("request", {}).get("symbol")
        for item in reports
        if _hourly_trade_event_is_fresh(item, freshness_checked_at)
    }
    verified_fresh = len(fresh_symbols)
    unverified_freshness = len(reports) - verified_fresh
    sources = sorted({
        str(item.get("candle_window", {}).get("exchange", "unknown"))
        for item in reports
    })
    fallback_used = any(item.get("request", {}).get("fallback_used") is True for item in reports)
    # Full completion means every requested symbol has validated candles and a
    # fresh same-venue trade event. Candle-only or stale results remain partial.
    status = (
        "completed"
        if len(reports) == len(HOURLY_RESEARCH_SYMBOLS) and not errors
        and verified_fresh == len(HOURLY_RESEARCH_SYMBOLS)
        else "partial" if reports else "unavailable"
    )
    cache_ttl = 3600 if status == "completed" else 300 if status == "partial" else 60
    report_by_symbol = {
        item.get("request", {}).get("symbol"): {
            **item,
            "data_status": (
                "fresh" if _hourly_trade_event_is_fresh(item, freshness_checked_at)
                else "stale_or_unverified"
            ),
        }
        for item in reports
    }
    return {
        "schema_version": "1.1",
        "report_type": "hourly_market_research",
        "generation_mode": "on_demand_hourly_cache",
        "status": status,
        "data_status": "fresh" if status == "completed" else "partial_or_unavailable",
        "started_at": started_at,
        "generated_at": generated_at,
        "last_attempted_at": generated_at,
        "last_successful_scan_at": generated_at if reports else previous_successful_scan_at,
        "last_complete_scan_at": generated_at if status == "completed" else previous_complete_scan_at,
        "last_successful_fresh_scan_at": generated_at if status == "completed" else previous_complete_scan_at,
        "scheduled_interval_hours": 1,
        "cache_ttl_seconds": cache_ttl,
        "source": "Binance Spot primary with restriction-safe Bybit Spot fallback; actual source is recorded per symbol.",
        "sources": sources,
        "fallback_used": fallback_used,
        "coverage": list(HOURLY_RESEARCH_SYMBOLS),
        "timeframe": "1h",
        "requested_candles": HOURLY_RESEARCH_CANDLES,
        "scan_deadline_seconds": HOURLY_RESEARCH_SCAN_DEADLINE_SECONDS,
        "scan_elapsed_seconds": elapsed_seconds,
        "scan_counts": {
            "symbols_requested": len(HOURLY_RESEARCH_SYMBOLS),
            "symbols_scanned_successfully": len(reports),
            "symbols_failed": len(errors),
            "symbols_with_verified_recent_trade": verified_fresh,
            "symbols_with_unverified_freshness": unverified_freshness,
            "fallback_symbols": sum(
                1 for item in reports if item.get("request", {}).get("fallback_used") is True
            ),
        },
        "reports": [report_by_symbol[symbol] for symbol in HOURLY_RESEARCH_SYMBOLS if symbol in report_by_symbol],
        "errors": errors,
        "freshness_warnings": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "data_status": "stale_or_unverified",
                "reason": item.get("data_quality", {}).get("recent_trade_error")
                or "No fresh, same-venue event timestamp was verified.",
            }
            for item in reports
            if not _hourly_trade_event_is_fresh(item, freshness_checked_at)
        ],
        "limitations": [
            "The dashboard generates this snapshot on demand and caches it for up to one hour only when all five symbols have valid candles and verified fresh same-venue trades; partial or unavailable snapshots retry sooner.",
            "Render Free sleep/restart clears the process-local cache. A new snapshot is generated when the service is awake and the dashboard requests it.",
            "Binance Spot is primary; Bybit Spot is independently queried after eligible transient failures and Binance 418 IP bans. Binance remains paused during a 418 ban; 403/429/451 remain fail-closed.",
            "Every latest-trade observation must come from the same venue as its candle window and carries its own event timestamp.",
            "Indicators describe historical OHLCV candles and are not predictions or trading instructions. Candle data alone is never latest-trade freshness verification.",
        ],
    }


@app.get("/api/v1/research/hourly/{report_name}", tags=["AI research"])
def get_hourly_research_report(report_name: str, force: bool = Query(default=False)) -> dict:
    """Return an on-demand cached report; forced regeneration is limited to one per five minutes."""
    if report_name not in {"latest", "history"}:
        raise HTTPException(status_code=404, detail="Unknown research report.")
    if report_name == "history":
        if not _hourly_research_lock.acquire(timeout=HOURLY_RESEARCH_LOCK_WAIT_SECONDS):
            raise HTTPException(
                status_code=503,
                detail={
                    "error": "Hourly research is being generated; history is temporarily busy.",
                    "retry_after_seconds": 5,
                    "data_status": "unavailable",
                },
                headers={"Retry-After": "5"},
            )
        try:
            return {
                "schema_version": "1.0", "retention_runs": 24,
                "reports": list(_hourly_research_history[-24:]),
                "storage": "process_local",
                "limitations": ["History is process-local and is cleared when the free service restarts or sleeps."],
            }
        finally:
            _hourly_research_lock.release()

    if force and os.getenv("APP_ACCESS_MODE", "public").strip().lower() != "private":
        raise HTTPException(status_code=403, detail="Forced report regeneration requires private application access.")

    if not _hourly_research_lock.acquire(timeout=HOURLY_RESEARCH_LOCK_WAIT_SECONDS):
        raise HTTPException(
            status_code=503,
            detail={
                "error": "An hourly research scan is already in progress.",
                "retry_after_seconds": 5,
                "data_status": "unavailable",
            },
            headers={"Retry-After": "5"},
        )
    try:
        now = time.monotonic()
        cached_report = _hourly_research_cache.get("report")
        cached_at = _hourly_research_cache.get("cached_at", 0.0)
        if cached_report is not None:
            age = max(0.0, now - cached_at)
            ttl = int(cached_report.get("cache_ttl_seconds", 3600))
            if age < ttl and not force and _hourly_cached_report_has_fresh_trade_events(cached_report):
                return {
                    **cached_report, "cache_status": "cached",
                    "cache_age_seconds": round(age, 2),
                }

        if force:
            last_forced_at = _hourly_force_refresh_last_started_at.get(report_name)
            if last_forced_at is not None:
                remaining = _hourly_force_refresh_cooldown_seconds - (now - last_forced_at)
                if remaining > 0:
                    retry_after = max(1, int(remaining + 0.999))
                    raise HTTPException(
                        status_code=429,
                        detail={
                            "error": "Forced hourly research refresh is cooling down.",
                            "retry_after_seconds": retry_after,
                            "cooldown_seconds": _hourly_force_refresh_cooldown_seconds,
                        },
                        headers={"Retry-After": str(retry_after)},
                    )
            _hourly_force_refresh_last_started_at[report_name] = now

        report = _generate_hourly_research_snapshot()
        _hourly_research_cache["report"] = report
        _hourly_research_cache["cached_at"] = time.monotonic()
        _hourly_research_history.append(_hourly_research_history_entry(report))
        del _hourly_research_history[:-24]
        return {**report, "cache_status": "fresh", "cache_age_seconds": 0}
    finally:
        _hourly_research_lock.release()



@app.get("/api/v1/research/binance-futures/{symbol}", tags=["AI research"])
def get_binance_futures_research(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=30, le=500),
) -> dict:
    """Fetch a cached, read-only USD-M Futures market research snapshot on demand."""
    _require_binance_data_access("binance_futures")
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
        "data_use_gate_enforced": True,
        "provider_data_use": provider_clearance_report(),
        "sources": [
            {"exchange": "binance", "status": "configured_not_checked" if BINANCE_DATA_ACCESS_ENABLED else "unavailable",
             "access_enabled": BINANCE_DATA_ACCESS_ENABLED, "live_verified": False,
             "available_data": ["ticker_price", "recent_trade", "rolling_24h_statistics", "ohlcv_klines"] if BINANCE_DATA_ACCESS_ENABLED else [],
             "limitations": ["Ticker endpoint has no source event timestamp; use recent_trade for event-time freshness.", "Recent trade is live_verified only when event age is within the requested threshold.", "Kline timestamps are candle boundaries, not latest-trade timestamps.", "Disabled by default pending written clarification for hosting and AI-assisted use under the Binance API Market Data Terms (2026-12-04), section 4.3."]},
            {"exchange": "binance_futures", "status": "configured_not_checked" if BINANCE_DATA_ACCESS_ENABLED else "unavailable",
             "access_enabled": BINANCE_DATA_ACCESS_ENABLED, "live_verified": False,
             "available_data": ["mark_and_index_price", "funding_history", "open_interest", "open_interest_history", "taker_flow", "global_long_short_ratio", "order_book_depth", "completed_ohlcv"] if BINANCE_DATA_ACCESS_ENABLED else [],
             "limitations": ["USD-M Futures public market data only; no account or order endpoints.", "Each section is loaded only when requested and cached for 60 seconds.", "Top-trader ratio endpoints requiring an API key are intentionally omitted.", "Historical liquidation event stream is not included; no liquidation risk score is produced.", "Disabled by default pending written clarification for hosted and AI-assisted use."]},
            {"exchange": "coinbase", "status": "configured_not_checked" if COINBASE_DATA_ACCESS_ENABLED else "unavailable",
             "access_enabled": COINBASE_DATA_ACCESS_ENABLED, "live_verified": False,
             "available_data": ["recent_trade", "ohlcv_candles"] if COINBASE_DATA_ACCESS_ENABLED else [],
             "limitations": ["Recent trade is live_verified only when event age is within the requested threshold.", "Candle start is a bucket boundary, not a latest-trade timestamp.", "Public candle endpoint is window-limited to 350 records.", "Disabled by default pending written permission for use related to operation of AI technologies."]},
            {"provider": "coinpaprika", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["top_market_cap_tickers", "aggregated_usd_prices"],
             "limitations": ["Free endpoint requires no API key; 20,000 requests/month per IP and up to 2,000 assets.", "Free data refreshes on average every five minutes; published licence is personal-use with attribution, not cleared for this hosted ChatGPT-facing relay.", "Aggregated prices are not exchange-specific trades."]},
            {"provider": "coinlore", "status": "configured_not_checked", "live_verified": False,
             "available_data": [
                 "top_10000_market_cap_rankings", "aggregated_usd_prices",
                 "daily_usd_ohlcv", "intraday_usd_price_observations_1h_or_30m",
             ],
             "data_shape": {
                 "daily_ohlcv": True, "intraday_ohlcv": False,
                 "intraday_observations_are_ohlc": False,
                 "exchange_specific_trade_events": False,
                 "exchange_specific_futures_candles": False,
             },
             "limitations": [
                 "Keyless API; API documentation advertises free website/trading-tool/research use with visible attribution and AI/MCP integration.",
                 "General Terms of Use section 6 separately prohibits copying or redistribution without express written consent; permission for this hosted ChatGPT-facing relay is unresolved.",
                 "No monthly quota; fair-use guidance recommends about one request per second and caching.",
                 "Intraday history is hourly or 30-minute USD price observations for the last 24 hours, not OHLCV candles.",
                 "Daily OHLCV is aggregated USD data, not exchange-specific trades or USD-M Futures candles.",
             ]},
            {"exchange": "bybit", "status": "configured_not_checked" if BYBIT_DATA_ACCESS_ENABLED else "unavailable",
             "access_enabled": BYBIT_DATA_ACCESS_ENABLED, "live_verified": False,
             "available_data": ["spot_tickers", "linear_derivatives_tickers", "inverse_derivatives_tickers", "spot_ohlcv_klines"] if BYBIT_DATA_ACCESS_ENABLED else [],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kline timestamps are candle bucket boundaries, not latest-trade timestamps.", "Bybit Spot candles are used only as a separately attributed fallback when Binance candles fail.", "Only markets listed on Bybit are available.", "Disabled by default pending written clarification for use from the Render Singapore region."]},
            {"exchange": "kraken", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "best_bid_ask", "24h_volume"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kraken uses venue-native pair identifiers such as XBTUSD."]},
        ],
        "message": "Provider adapters and two aggregated global asset-data providers are configured. Access flags and policy gates are reported separately; this endpoint does not probe upstream connectivity.",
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
    """Return a Bybit V5 ticker snapshot only when provider access is enabled."""
    if not BYBIT_DATA_ACCESS_ENABLED:
        raise HTTPException(status_code=503, detail={
            "source": "bybit", "error": "Bybit data access is disabled pending provider/jurisdiction clearance.",
            "data_status": "unavailable", "provider_access_enabled": False,
        })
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
    _require_binance_data_access()
    try:
        return binance_adapter.get_price(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/stats/24h/binance/{symbol}", tags=["market data"])
def get_binance_24h_stats(symbol: str) -> dict:
    """Return Binance rolling 24-hour price movement and volume, not live-verified."""
    _require_binance_data_access()
    try:
        return binance_adapter.get_24h_stats(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/last-trade/binance/{symbol}", tags=["market data"])
def get_binance_last_trade(symbol: str, max_age_seconds: int = Query(default=30, ge=1, le=300)) -> dict:
    """Return the latest public Binance trade with event-time freshness verification."""
    _require_binance_data_access()
    try:
        return binance_adapter.get_recent_trade(symbol, max_age_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/last-trade/coinbase/{product_id}", tags=["market data"])
def get_coinbase_last_trade(product_id: str, max_age_seconds: int = Query(default=30, ge=1, le=300)) -> dict:
    """Return the newest Coinbase trade only when provider terms have been cleared."""
    if not COINBASE_DATA_ACCESS_ENABLED:
        raise HTTPException(status_code=503, detail={
            "source": "coinbase", "error": "Coinbase data access is disabled pending written permission for AI-technology use.",
            "data_status": "unavailable", "provider_access_enabled": False,
        })
    try:
        return coinbase_adapter.get_recent_trade(product_id, max_age_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "coinbase") from exc


@app.get("/api/v1/candles/{symbol}", tags=["market data"])
def get_candles(symbol: str, interval: str = Query(default="1m"), limit: int = Query(default=100, ge=1, le=500)) -> dict:
    _require_binance_data_access()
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
    if not COINBASE_DATA_ACCESS_ENABLED:
        raise HTTPException(status_code=503, detail={
            "source": "coinbase", "error": "Coinbase data access is disabled pending written permission for AI-technology use.",
            "data_status": "unavailable", "provider_access_enabled": False,
        })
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
    if not BYBIT_DATA_ACCESS_ENABLED:
        raise HTTPException(status_code=503, detail={
            "source": "bybit", "error": "Bybit data access is disabled pending provider/jurisdiction clearance.",
            "data_status": "unavailable", "provider_access_enabled": False,
        })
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
    """Compare 1h/4h/6h candles with server-time, continuity, OHLCV and cache-age validation."""
    _require_binance_data_access()
    normalized = symbol.strip().upper()
    interval_ms_map = {"1h": 3_600_000, "4h": 14_400_000, "6h": 21_600_000}
    bundle_deadline = time.monotonic() + MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS
    cache_key = (normalized, limit, require_server_time)

    def validate_market_window(market: dict, interval: str) -> dict:
        """Validate one venue-native series before it can enter research analysis."""
        interval_ms = interval_ms_map[interval]
        if not isinstance(market, dict):
            raise ExchangeDataError("Candle source returned a non-object response.")
        venue = market.get("exchange")
        if venue not in {"binance", "bybit"} or market.get("symbol") != normalized or market.get("timeframe") != interval:
            raise ExchangeDataError("Candle source returned a mismatched venue, symbol, or timeframe.")
        candles = market.get("candles")
        if not isinstance(candles, list) or len(candles) < limit:
            actual = len(candles) if isinstance(candles, list) else 0
            raise ExchangeDataError(f"{venue} returned {actual} candles; {limit} were requested.")
        received_at = parse_utc_time(market.get("received_at"))
        if received_at is None:
            raise ExchangeDataError("Candle source receipt timestamp is missing or invalid.")
        if venue == "binance":
            if market.get("completion_time_reference") != "exchange_server_time":
                raise ExchangeDataError("Binance candle finality lacks exchange server-time provenance.")
            server_time = parse_utc_time(market.get("completion_time_timestamp"))
            close_time_inclusive = True
        else:
            server_time = parse_utc_time(market.get("source_timestamp"))
            reported_age = market.get("source_age_ms")
            if (
                server_time is None
                or isinstance(market.get("source_timestamp_ms"), bool)
                or not isinstance(market.get("source_timestamp_ms"), int)
                or isinstance(reported_age, bool)
                or not isinstance(reported_age, int)
                or not -5_000 <= reported_age <= 30_000
                or abs(
                    int(server_time.timestamp() * 1000) - market["source_timestamp_ms"]
                ) > 1_000
            ):
                raise ExchangeDataError("Bybit exchange server-time evidence is missing, stale, or inconsistent.")
            close_time_inclusive = False
        if server_time is None:
            raise ExchangeDataError(f"{venue} exchange server-time timestamp is missing or invalid.")
        source_age_ms = int((received_at - server_time).total_seconds() * 1000)
        if not -5_000 <= source_age_ms <= 30_000:
            raise ExchangeDataError(f"{venue} exchange server-time timestamp is stale or clock-skewed.")
        if venue == "bybit" and abs(source_age_ms - market["source_age_ms"]) > 2_000:
            raise ExchangeDataError("Bybit reported server-time age does not match its receipt timestamp.")
        continuity = continuity_error(
            candles, interval_ms, require_close_time=True,
            close_time_inclusive=close_time_inclusive,
        )
        if continuity:
            raise ExchangeDataError(f"Candle continuity validation failed: {continuity}")
        values_error = ohlc_error(candles)
        if values_error:
            raise ExchangeDataError(f"Candle OHLCV validation failed: {values_error}")
        for candle in candles:
            if not isinstance(candle.get("is_closed"), bool):
                raise ExchangeDataError("Candle finality metadata is missing or invalid.")
            opened = parse_utc_time(candle.get("open_time"))
            closed = parse_utc_time(candle.get("close_time"))
            if opened is None or closed is None:
                raise ExchangeDataError("Candle open/close timestamp is missing or invalid.")
            if int(opened.timestamp() * 1000) % interval_ms != 0:
                raise ExchangeDataError("Candle open timestamp is not aligned to the requested interval.")
            if opened > server_time + timedelta(milliseconds=5_000):
                raise ExchangeDataError("Candle window contains a future-dated open timestamp.")
            expected_closed = closed < server_time if venue == "binance" else closed <= server_time
            if candle.get("is_closed") is not expected_closed:
                raise ExchangeDataError("Candle finality flag disagrees with exchange server time.")
        completed = [item for item in candles if item.get("is_closed") is True]
        if not completed:
            raise ExchangeDataError("Candle source returned no completed candles.")
        latest_close = parse_utc_time(completed[-1].get("close_time"))
        candle_age_ms = int((server_time - latest_close).total_seconds() * 1000)
        if not -5_000 <= candle_age_ms <= interval_ms + 15_000:
            raise ExchangeDataError(f"Latest completed {interval} candle is stale or future-dated ({candle_age_ms} ms).")
        return {
            "server_time": server_time.isoformat(),
            "source_age_ms": source_age_ms,
            "latest_completed_candle_close_time": completed[-1]["close_time"],
            "latest_completed_candle_age_ms": candle_age_ms,
            "completed_candle_count": len(completed),
            "candle_count": len(candles),
        }

    def load_candle_bundle():
        results = []
        server_time_ms = None
        server_time_error = None
        server_time_exception = None
        restricted_error = None
        binance_ban_error = None
        bybit_restriction = None
        remaining = bundle_deadline - time.monotonic()
        if remaining <= 0:
            server_time_error = {
                "source": "binance", "error": "Candle bundle deadline expired before server time was fetched.",
                "upstream_status": None, "retry_after": None,
            }
        else:
            try:
                server_time_ms = binance_adapter.get_server_time_ms(
                    timeout_seconds=min(binance_adapter.timeout_seconds, remaining)
                )
            except ExchangeDataError as exc:
                server_time_exception = exc
                server_time_error = {
                    "source": "binance", "error": str(exc),
                    "upstream_status": exc.status_code, "retry_after": exc.retry_after,
                    "upstream_detail": exc.response_detail,
                }
                if exc.status_code in (403, 429, 451):
                    restricted_error = exc
                elif exc.status_code == 418:
                    binance_ban_error = exc

        def append_unavailable(
            interval: str, message: str, *, exchange: str = "binance",
            upstream_status: int | None = None, retry_after: str | None = None,
            primary_error: ExchangeDataError | None = None, detail=None,
            restricted: bool = False, deadline_exceeded: bool = False,
        ):
            results.append({
                "timeframe": interval, "exchange": exchange,
                "data_status": "unavailable", "live_verified": False,
                "error": message, "upstream_status": upstream_status,
                "retry_after": retry_after, "upstream_detail": detail,
                "restricted_provider": restricted,
                "deadline_exceeded": deadline_exceeded,
                "fallback": {
                    "used": False,
                    "from": "binance" if primary_error is not None else None,
                    "attempted": primary_error is not None,
                    "primary_error": str(primary_error) if primary_error is not None else message,
                    "primary_upstream_status": primary_error.status_code if primary_error is not None else upstream_status,
                    "primary_retry_after": primary_error.retry_after if primary_error is not None else retry_after,
                    "primary_upstream_detail": primary_error.response_detail if primary_error is not None else detail,
                },
            })

        for interval in ("1h", "4h", "6h"):
            remaining = bundle_deadline - time.monotonic()
            if remaining <= 0:
                append_unavailable(interval, "Multi-timeframe candle bundle deadline exceeded.", deadline_exceeded=True)
                continue
            if restricted_error is not None:
                append_unavailable(
                    interval, str(restricted_error), upstream_status=restricted_error.status_code,
                    retry_after=restricted_error.retry_after, primary_error=restricted_error,
                    detail=restricted_error.response_detail, restricted=True,
                )
                continue

            primary_error = binance_ban_error or server_time_exception
            market = None
            if primary_error is None:
                try:
                    market = binance_adapter.get_klines(
                        normalized, interval, limit, server_time_ms=server_time_ms,
                        timeout_seconds=min(binance_adapter.timeout_seconds, remaining),
                    )
                    metrics = validate_market_window(market, interval)
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                except ExchangeDataError as exc:
                    primary_error = exc
                    if exc.status_code in (403, 429, 451):
                        restricted_error = exc
                        append_unavailable(
                            interval, str(exc), upstream_status=exc.status_code,
                            retry_after=exc.retry_after, primary_error=exc,
                            detail=exc.response_detail, restricted=True,
                        )
                        continue
                    if exc.status_code == 418:
                        binance_ban_error = exc
                    market = None

            if primary_error is not None and primary_error.status_code in (403, 429, 451):
                restricted_error = primary_error
                append_unavailable(
                    interval, str(primary_error), upstream_status=primary_error.status_code,
                    retry_after=primary_error.retry_after, primary_error=primary_error,
                    detail=primary_error.response_detail, restricted=True,
                )
                continue

            if market is None:
                remaining = bundle_deadline - time.monotonic()
                if remaining <= 0:
                    append_unavailable(
                        interval, str(primary_error or "Candle bundle deadline exceeded."),
                        primary_error=primary_error, deadline_exceeded=True,
                    )
                    continue
                if not BYBIT_DATA_ACCESS_ENABLED:
                    append_unavailable(
                        interval,
                        "Bybit fallback is disabled pending provider/jurisdiction clearance.",
                        exchange="bybit",
                        primary_error=primary_error,
                    )
                    continue
                if bybit_restriction is not None:
                    append_unavailable(
                        interval, str(bybit_restriction), exchange="bybit",
                        upstream_status=bybit_restriction.status_code,
                        retry_after=bybit_restriction.retry_after,
                        primary_error=primary_error,
                        detail=bybit_restriction.response_detail, restricted=True,
                    )
                    continue
                try:
                    market = bybit_adapter.get_klines(
                        normalized, interval, limit, category="spot",
                        timeout_seconds=min(bybit_adapter.timeout_seconds, remaining),
                    )
                    metrics = validate_market_window(market, interval)
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                except ExchangeDataError as fallback_error:
                    if fallback_error.status_code in (403, 418, 429, 451):
                        bybit_restriction = fallback_error
                    append_unavailable(
                        interval, str(fallback_error), exchange="bybit",
                        upstream_status=fallback_error.status_code,
                        retry_after=fallback_error.retry_after,
                        primary_error=primary_error, detail=fallback_error.response_detail,
                        restricted=fallback_error.status_code in (403, 418, 429, 451),
                    )
                    continue

            if time.monotonic() >= bundle_deadline:
                append_unavailable(
                    interval, "Multi-timeframe candle bundle deadline exceeded after provider response.",
                    deadline_exceeded=True,
                )
                continue
            venue = market["exchange"]
            try:
                analysis = analyze_candles(market["candles"])
            except ValueError as exc:
                append_unavailable(
                    interval, f"Local candle analysis rejected the validated {venue} window: {exc}",
                    exchange=venue, primary_error=primary_error,
                )
                continue
            is_fallback = primary_error is not None
            results.append({
                "timeframe": interval, "symbol": normalized, "exchange": venue,
                "source": market["source"], "source_url": market["source_url"],
                "source_timestamp": metrics["server_time"],
                "source_timestamp_semantics": "exchange_server_time",
                "latest_completed_candle_close_time": metrics["latest_completed_candle_close_time"],
                "latest_completed_candle_age_ms": metrics["latest_completed_candle_age_ms"],
                "completed_candle_count": metrics["completed_candle_count"],
                "source_age_ms": metrics["source_age_ms"],
                "received_at": market["received_at"],
                "candle_count": metrics["candle_count"], "requested_candles": limit,
                "analysis_candle_count": analysis.get("candle_count"),
                "completed_candles_only": analysis.get("completed_candles_only", False),
                "completion_time_reference": "exchange_server_time",
                "completion_time_timestamp": metrics["server_time"],
                "timestamp_semantics": market.get("timestamp_semantics"),
                "data_status": "fresh", "live_verified": False, "analysis": analysis,
                "fallback": {
                    "used": is_fallback, "attempted": is_fallback,
                    "from": "binance" if is_fallback else None,
                    "primary_error": str(primary_error) if is_fallback else None,
                    "primary_upstream_status": primary_error.status_code if is_fallback else None,
                    "primary_retry_after": primary_error.retry_after if is_fallback else None,
                    "primary_upstream_detail": primary_error.response_detail if is_fallback else None,
                },
            })

        successful = [item for item in results if "analysis" in item]
        if not successful and restricted_error is not None:
            return {
                "results": results, "exchanges": [], "fallback_used": False,
                "server_time_error": server_time_error, "restricted_provider": True,
                "deadline_exceeded": any(item.get("deadline_exceeded") is True for item in results),
            }
        if not successful:
            retry_after = binance_ban_error.retry_after if binance_ban_error is not None else None
            headers = {"Retry-After": retry_after} if retry_after else None
            raise HTTPException(status_code=503, detail={
                "error": "No timeframe data could be retrieved and validated from the enabled research providers.",
                "server_time_error": server_time_error, "results": results,
                "deadline_seconds": MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS,
            }, headers=headers)
        exchanges = sorted({item["exchange"] for item in successful})
        return {
            "results": results, "exchanges": exchanges,
            "fallback_used": any(item.get("fallback", {}).get("used") for item in successful),
            "server_time_error": server_time_error,
            "restricted_provider": restricted_error is not None or bybit_restriction is not None or binance_ban_error is not None,
            "deadline_exceeded": any(item.get("deadline_exceeded") is True for item in results),
        }

    bundle, cache_status, cache_age = _MULTI_TIMEFRAME_CANDLE_CACHE.get_or_create(cache_key, load_candle_bundle)

    def apply_cache_age(snapshot: dict, age_seconds: float) -> bool:
        """Advance candle/server ages by cache residence time; return whether any series expired."""
        cache_age_ms = int(round(age_seconds * 1000))
        expired = False
        for item in snapshot.get("results", []):
            if "analysis" not in item:
                continue
            interval_ms = interval_ms_map[item["timeframe"]]
            candle_age_ms = item["latest_completed_candle_age_ms"] + cache_age_ms
            source_age_ms = item["source_age_ms"] + cache_age_ms
            if not -5_000 <= candle_age_ms <= interval_ms + 15_000 or not -5_000 <= source_age_ms <= 30_000:
                expired = True
                item["data_status"] = "stale"
                item["live_verified"] = False
                item["error"] = "Candle or exchange-server-time evidence expired while held in the process cache."
                item.pop("analysis", None)
            else:
                item["latest_completed_candle_age_ms"] = candle_age_ms
                item["source_age_ms"] = source_age_ms
                item["data_status"] = "cached" if age_seconds > 0 else "fresh"
        return expired

    expired_cache = apply_cache_age(bundle, cache_age)
    cache_refreshed_after_stale = False
    if expired_cache:
        # Invalidate and force one refresh even if the initial fill crossed the
        # freshness boundary while this request was being assembled.
        _MULTI_TIMEFRAME_CANDLE_CACHE.delete(cache_key)
        bundle, cache_status, cache_age = _MULTI_TIMEFRAME_CANDLE_CACHE.get_or_create(cache_key, load_candle_bundle)
        cache_refreshed_after_stale = True
        apply_cache_age(bundle, cache_age)

    results = bundle["results"]
    successful = [item for item in results if "analysis" in item]
    exchanges = sorted({item["exchange"] for item in successful})
    fallback_used = any(item.get("fallback", {}).get("used") for item in successful)
    market_observation = None
    market_observation_error = None
    if len(successful) == 3 and exchanges in (["binance"], ["bybit"]):
        trade_adapter = binance_adapter if exchanges == ["binance"] else bybit_adapter
        trade_exchange = exchanges[0]
        try:
            market_observation = (
                trade_adapter.get_recent_trade(normalized)
                if trade_exchange == "binance"
                else trade_adapter.get_recent_trade(normalized, category="spot")
            )
        except ExchangeDataError as exc:
            market_observation_error = {
                "exchange": trade_exchange, "error": str(exc),
                "upstream_status": exc.status_code, "retry_after": exc.retry_after,
                "upstream_detail": exc.response_detail,
            }
    else:
        market_observation_error = {
            "error": "A same-venue event-time trade observation is unavailable for these candle sources.",
            "candle_exchanges": exchanges,
        }
    trade_event_time = parse_utc_time(market_observation.get("source_timestamp")) if isinstance(market_observation, dict) else None
    trade_received_time = parse_utc_time(market_observation.get("received_at")) if isinstance(market_observation, dict) else None
    trade_now = datetime.now(timezone.utc)
    trade_event_age_ms = (trade_now - trade_event_time).total_seconds() * 1000 if trade_event_time else None
    trade_receipt_age_ms = (trade_now - trade_received_time).total_seconds() * 1000 if trade_received_time else None
    trade_freshness = market_observation.get("freshness") if isinstance(market_observation, dict) else None
    declared_trade_age_ms = (
        trade_freshness.get("age_ms") if isinstance(trade_freshness, dict)
        else market_observation.get("source_age_ms") if isinstance(market_observation, dict) else None
    )
    try:
        trade_price = float(market_observation.get("price")) if isinstance(market_observation, dict) else float("nan")
        trade_size = float(market_observation.get("size")) if isinstance(market_observation, dict) else float("nan")
    except (TypeError, ValueError, OverflowError):
        trade_price = trade_size = float("nan")
    trade_verified = bool(
        market_observation
        and market_observation.get("exchange") == (exchanges[0] if len(exchanges) == 1 else None)
        and market_observation.get("symbol") == normalized
        and market_observation.get("live_verified") is True
        and market_observation.get("data_status") == "verified_recent_trade"
        and trade_event_age_ms is not None and -5_000 <= trade_event_age_ms <= 30_000
        and trade_receipt_age_ms is not None and -5_000 <= trade_receipt_age_ms <= 30_000
        and isinstance(declared_trade_age_ms, (int, float)) and not isinstance(declared_trade_age_ms, bool)
        and abs((trade_received_time - trade_event_time).total_seconds() * 1000 - declared_trade_age_ms) <= 2_000
        and trade_price > 0 and trade_price < float("inf")
        and trade_size > 0 and trade_size < float("inf")
    )
    all_exchange_clocks = bool(successful) and all(
        item.get("completion_time_reference") == "exchange_server_time" for item in successful
    )
    return {
        "schema_version": "1.1",
        "exchange": exchanges[0] if len(exchanges) == 1 else "mixed" if exchanges else "unavailable",
        "exchanges": exchanges,
        "primary_exchange": "binance", "fallback_exchange": "bybit",
        "fallback_used": fallback_used, "symbol": normalized,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "candle_cache_status": "refreshed_after_stale" if cache_refreshed_after_stale else cache_status,
        "candle_cache_age_seconds": cache_age,
        "market_observation": market_observation,
        "market_observation_error": market_observation_error,
        "server_time_error": bundle.get("server_time_error"),
        "restricted_provider": bundle.get("restricted_provider", False),
        "candle_completion_time_reference": (
            "exchange_server_time" if all_exchange_clocks and len(exchanges) == 1
            else "per_timeframe_exchange_server_time" if all_exchange_clocks and len(exchanges) > 1
            else "unverified"
        ),
        "candle_bundle_deadline_seconds": MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS,
        "candle_bundle_deadline_exceeded": bundle.get("deadline_exceeded", False),
        "cache_refreshed_after_stale": cache_refreshed_after_stale,
        "live_verified": trade_verified, "timeframes": results,
        "limitations": [
            "Each timeframe records its actual venue, exchange server timestamp and receipt timestamp.",
            "Candle windows require the requested coverage, interval alignment, continuity, valid OHLCV, and venue-specific server-time finality.",
            "Cache residence time is added to the server and latest-candle ages; expired entries are invalidated and refreshed once.",
            "The recent trade is refreshed on every request and must match the symbol and venue of all three candle windows.",
            "No candle series is blended across exchanges; mixed-venue timeframes are not eligible for one single-venue directional signal.",
            "Binance HTTP 418 pauses Binance under a shared cooldown; remaining timeframes use independently attributed Bybit Spot without retrying Binance. HTTP 403/429/451 remain fail-closed.",
            "Candle data is historical context and is never marked live-verified.",
        ],
    }

@app.get("/api/v1/analysis/signal/{symbol}", tags=["analysis"])
def get_public_market_signal(symbol: str) -> dict:
    """Return bounded three-timeframe conditional research; never place orders."""
    _require_binance_data_access()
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


@app.get("/api/v1/research/summary/{symbol}", tags=["AI research"])
def get_research_summary(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=50, le=500),
) -> dict:
    """Return a reproducible, provenance-rich research snapshot for AI clients."""
    _require_binance_data_access()
    interval_ms_map = {
        "1s": 1_000, "1m": 60_000, "3m": 180_000, "5m": 300_000,
        "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
        "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
        "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000,
    }
    interval_ms = interval_ms_map.get(interval)
    if interval_ms is None:
        raise HTTPException(status_code=422, detail="Unsupported fixed-duration research interval.")

    def validate_market_window(market: dict) -> None:
        if not isinstance(market, dict):
            raise ExchangeDataError("The candle source returned a non-object response.")
        if market.get("symbol") != symbol.strip().upper() or market.get("timeframe") != interval:
            raise ExchangeDataError("The candle source returned a different symbol or timeframe.")
        candles = market.get("candles")
        if not isinstance(candles, list) or len(candles) < limit:
            raise ExchangeDataError(
                f"The candle source returned fewer than the {limit} requested candles."
            )
        if market.get("exchange") not in {"binance", "bybit"}:
            raise ExchangeDataError("The candle source venue is not recognized.")
        if any(not isinstance(item.get("is_closed"), bool) for item in candles if isinstance(item, dict)):
            raise ExchangeDataError("Candle finality metadata is missing or invalid.")
        if market.get("exchange") == "binance":
            if market.get("completion_time_reference") != "exchange_server_time":
                raise ExchangeDataError("Binance candles were not verified against exchange server time.")
            if parse_utc_time(market.get("completion_time_timestamp")) is None:
                raise ExchangeDataError("Binance exchange server-time timestamp is missing or invalid.")
            close_time_inclusive = True
        else:
            if (
                isinstance(market.get("source_timestamp_ms"), bool)
                or not isinstance(market.get("source_timestamp_ms"), int)
                or parse_utc_time(market.get("source_timestamp")) is None
            ):
                raise ExchangeDataError("Bybit exchange server-time timestamp is missing or invalid.")
            if market.get("source_age_ms") is None or not -5_000 <= market["source_age_ms"] <= 30_000:
                raise ExchangeDataError("Bybit candle response server time is stale or clock-skewed.")
            close_time_inclusive = False
        continuity = continuity_error(
            candles, interval_ms, require_close_time=True,
            close_time_inclusive=close_time_inclusive,
        )
        if continuity:
            raise ExchangeDataError(f"Candle continuity validation failed: {continuity}")
        source_time_value = (
            market.get("completion_time_timestamp")
            if market.get("exchange") == "binance"
            else market.get("source_timestamp")
        )
        source_time = parse_utc_time(source_time_value)
        if source_time is None:
            raise ExchangeDataError("The exchange server-time reference is missing or invalid.")
        parsed_candle_times = []
        for candle in candles:
            opened = parse_utc_time(candle.get("open_time"))
            closed = parse_utc_time(candle.get("close_time"))
            if opened is None or closed is None:
                raise ExchangeDataError("A candle is missing a valid timezone-aware timestamp.")
            parsed_candle_times.append((candle, opened, closed))

        # Check the entire window for future opens before checking per-candle
        # finality. Otherwise an earlier candle whose close crosses server time
        # can mask a later candle that is itself future-dated.
        if any(opened > source_time + timedelta(milliseconds=5_000)
               for _, opened, _ in parsed_candle_times):
            raise ExchangeDataError("The candle window contains a future-dated candle open.")

        for candle, opened, closed in parsed_candle_times:
            expected_closed = (
                closed < source_time
                if market.get("exchange") == "binance"
                else closed <= source_time
            )
            if candle.get("is_closed") is not expected_closed:
                raise ExchangeDataError("Candle finality metadata disagrees with exchange server time.")
        latest_closed = next((item for item in reversed(candles) if item.get("is_closed") is True), None)
        latest_close = parse_utc_time(latest_closed.get("close_time")) if latest_closed else None
        if source_time is None or latest_close is None:
            raise ExchangeDataError("The latest completed candle cannot be verified against exchange server time.")
        candle_age_ms = int((source_time - latest_close).total_seconds() * 1000)
        if not -5_000 <= candle_age_ms <= interval_ms + 15_000:
            raise ExchangeDataError(
                f"The latest completed candle is stale or future-dated (age {candle_age_ms} ms)."
            )
        market["latest_completed_candle_close_time"] = latest_closed["close_time"]
        market["latest_completed_candle_age_ms"] = candle_age_ms
        values_error = ohlc_error(candles)
        if values_error:
            raise ExchangeDataError(f"Candle OHLCV validation failed: {values_error}")

    def load_candle_analysis():
        fallback_used = False
        fallback_reason = None
        fallback_upstream_status = None
        fallback_retry_after = None
        fallback_upstream_detail = None
        try:
            # Exchange server time, not the API host's wall clock, determines
            # whether the current candle is complete.
            server_time_ms = binance_adapter.get_server_time_ms()
            market = binance_adapter.get_klines(
                symbol, interval, limit, server_time_ms=server_time_ms
            )
            validate_market_window(market)
        except ValueError:
            raise
        except ExchangeDataError as primary_error:
            fallback_reason = str(primary_error)
            fallback_upstream_status = primary_error.status_code
            fallback_retry_after = primary_error.retry_after
            fallback_upstream_detail = primary_error.response_detail
            # Do not attempt a second venue when Binance explicitly denies access
            # or reports a legal/regional restriction. Respect the restriction.
            if primary_error.status_code in (403, 418, 429, 451):
                # Do not call another venue after any explicit access, IP-ban, legal,
                # or rate-limit restriction. The source-specific response is
                # preserved and no alternate provider is queried.
                headers = {"Retry-After": primary_error.retry_after} if primary_error.retry_after else None
                raise HTTPException(
                    status_code=primary_error.status_code,
                    detail={
                        "source": "binance",
                        "error": str(primary_error),
                        "upstream_status": primary_error.status_code,
                        "upstream_detail": primary_error.response_detail,
                        "retry_after": primary_error.retry_after,
                        "data_status": "unavailable",
                        "fallback_attempted": False,
                    },
                    headers=headers,
                ) from primary_error
            if not BYBIT_DATA_ACCESS_ENABLED:
                raise HTTPException(status_code=503, detail={
                    "error": "Binance research data is unavailable and Bybit fallback is disabled pending provider/jurisdiction clearance.",
                    "binance": {
                        "error": str(primary_error), "upstream_status": primary_error.status_code,
                        "upstream_detail": primary_error.response_detail,
                        "retry_after": primary_error.retry_after,
                    },
                    "bybit": {
                        "error": "Bybit data access is disabled.",
                        "provider_access_enabled": False,
                        "data_status": "unavailable",
                    },
                    "data_status": "unavailable", "fallback_attempted": False,
                }, headers={"Retry-After": primary_error.retry_after} if primary_error.retry_after else None) from primary_error
            try:
                market = bybit_adapter.get_klines(symbol, interval, limit, category="spot")
                validate_market_window(market)
                fallback_used = True
            except ValueError:
                raise
            except ExchangeDataError as fallback_error:
                upstream_statuses = {primary_error.status_code, fallback_error.status_code}
                if 451 in upstream_statuses:
                    status_code = 451
                elif 403 in upstream_statuses:
                    status_code = 403
                elif 418 in upstream_statuses:
                    status_code = 418
                elif 429 in upstream_statuses:
                    status_code = 429
                elif upstream_statuses.intersection({500, 502, 503, 504}):
                    status_code = 503
                else:
                    status_code = 502
                retry_after = fallback_error.retry_after or primary_error.retry_after
                headers = {"Retry-After": retry_after} if retry_after else None
                raise HTTPException(status_code=status_code, detail={
                    "error": "Neither Binance nor Bybit returned a valid contiguous candle window.",
                    "binance": {"error": str(primary_error), "upstream_status": primary_error.status_code,
                                "upstream_detail": primary_error.response_detail,
                                "retry_after": primary_error.retry_after},
                    "bybit": {"error": str(fallback_error), "upstream_status": fallback_error.status_code,
                              "upstream_detail": fallback_error.response_detail,
                              "retry_after": fallback_error.retry_after},
                    "data_status": "unavailable",
                    "retry_after": retry_after,
                }, headers=headers) from fallback_error
        analysis = analyze_candles(market["candles"])
        return {
            "market": market, "analysis": analysis,
            "fallback_used": fallback_used, "fallback_reason": fallback_reason,
            "fallback_upstream_status": fallback_upstream_status,
            "fallback_retry_after": fallback_retry_after,
            "fallback_upstream_detail": fallback_upstream_detail,
        }

    cache_key = (symbol.strip().upper(), interval, limit)
    try:
        candle_payload, cache_status, cache_age = _RESEARCH_SUMMARY_CANDLE_CACHE.get_or_create(
            cache_key, load_candle_analysis
        )
        cache_refreshed_after_stale = False
        cache_freshness = _research_cache_freshness(
            candle_payload.get("market"), cache_age, interval_ms
        )
        if cache_status == "cached" and not cache_freshness.get("fresh"):
            # Invalidate only this symbol/timeframe entry, then perform one
            # single-flight upstream refresh instead of serving stale candles.
            _RESEARCH_SUMMARY_CANDLE_CACHE.delete(cache_key)
            candle_payload, cache_status, cache_age = _RESEARCH_SUMMARY_CANDLE_CACHE.get_or_create(
                cache_key, load_candle_analysis
            )
            cache_refreshed_after_stale = True
            cache_freshness = _research_cache_freshness(
                candle_payload.get("market"), cache_age, interval_ms
            )
        if not cache_freshness.get("fresh"):
            raise HTTPException(
                status_code=503,
                detail={
                    "source": candle_payload.get("market", {}).get("exchange"),
                    "error": "The research candle window is stale after cache-age validation.",
                    "data_status": "stale",
                    "freshness": cache_freshness,
                    "message": "No stale candle data was returned as fresh; retry after the next source refresh.",
                },
            )
        market = candle_payload["market"]
        # The returned cache entry is a deep copy. Adjust its source ages to
        # the present request time; never expose the age measured at cache fill.
        market["latest_completed_candle_age_ms"] = cache_freshness["candle_age_ms"]
        if market.get("exchange") == "bybit":
            market["source_age_ms"] = cache_freshness["source_age_ms"]
        analysis = candle_payload["analysis"]
        fallback_used = candle_payload["fallback_used"]
        fallback_reason = candle_payload.get("fallback_reason")
        fallback_upstream_status = candle_payload.get("fallback_upstream_status")
        fallback_retry_after = candle_payload.get("fallback_retry_after")
        fallback_upstream_detail = candle_payload.get("fallback_upstream_detail")
        trade = None
        trade_error = None
        trade_adapter = bybit_adapter if fallback_used else binance_adapter
        trade_source = "bybit" if fallback_used else "binance"
        try:
            # Refresh event-time observations on every request, from the same
            # venue as the candle window. Never combine cross-venue evidence.
            trade = (
                trade_adapter.get_recent_trade(symbol, category="spot")
                if fallback_used
                else trade_adapter.get_recent_trade(symbol)
            )
        except ExchangeDataError as exc:
            trade_error = {
                "source": trade_source, "error": str(exc),
                "upstream_status": exc.status_code,
                "upstream_detail": exc.response_detail,
                "retry_after": exc.retry_after,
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
                "primary_upstream_status": fallback_upstream_status,
                "primary_retry_after": fallback_retry_after,
                "primary_upstream_detail": fallback_upstream_detail,
                "candle_cache_status": cache_status,
                "candle_cache_age_seconds": cache_age,
                "candle_cache_age_applied_ms": cache_freshness["cache_age_ms"],
                "candle_cache_refreshed_after_stale": cache_refreshed_after_stale,
            },
            "market_observation": trade,
            "candle_window": {
                "exchange": market["exchange"], "symbol": market["symbol"],
                "timeframe": market["timeframe"], "source": market["source"],
                "source_url": market["source_url"],
                "source_timestamp": market.get("source_timestamp"),
                "source_timestamp_ms": market.get("source_timestamp_ms"),
                "completion_time_reference": market.get("completion_time_reference"),
                "completion_time_timestamp": market.get("completion_time_timestamp"),
                "source_age_ms": market.get("source_age_ms"),
                "received_at": market["received_at"],
                "latest_completed_candle_close_time": market.get("latest_completed_candle_close_time"),
                "latest_completed_candle_age_ms": market.get("latest_completed_candle_age_ms"),
                "candle_count": len(market["candles"]),
                "analysis_candle_count": analysis.get("candle_count"),
                "completed_candles_only": analysis.get("completed_candles_only", False),
                "first_candle_open": market["candles"][0]["open_time"],
                "last_candle_open": market["candles"][-1]["open_time"],
                "timestamp_semantics": market["timestamp_semantics"],
                "data_status": market["data_status"], "live_verified": False,
                "fallback": {
                    "used": fallback_used, "from": "binance" if fallback_used else None,
                    "reason": fallback_reason if fallback_used else None,
                    "primary_upstream_status": fallback_upstream_status if fallback_used else None,
                    "primary_retry_after": fallback_retry_after if fallback_used else None,
                    "primary_upstream_detail": fallback_upstream_detail if fallback_used else None,
                },
            },
            "technical_analysis": analysis,
            "data_quality": {
                "recent_trade_live_verified": bool(trade and trade["live_verified"]),
                "recent_trade_source": trade_source,
                "recent_trade_source_timestamp": trade.get("source_timestamp") if trade else None,
                "recent_trade_age_ms": trade.get("freshness", {}).get("age_ms") if trade and trade.get("freshness") else trade.get("source_age_ms") if trade else None,
                "recent_trade_error": trade_error,
                "candle_live_verified": False,
                "status": "fresh" if trade and trade.get("live_verified") is True else "stale_or_unverified",
            },
            "limitations": [
                "The candle window is historical OHLCV context; candle boundaries do not prove latest-trade freshness.",
                "Candle analysis may be served from a 15-second process-local cache; original source and receipt timestamps are preserved.",
                "The latest-trade observation is fetched on every request and is never cached with historical candles.",
                "Technical indicators are descriptive and are not predictions or trading instructions.",
                "When Binance candles are unavailable, Bybit Spot candles are used as a separately attributed fallback.",
                "Recent-trade freshness is verified against the event timestamp from the same venue as the candles.",
                "This report is an on-demand snapshot and is not persisted as a research record.",
            ],
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/assistant/market/{symbol}", response_class=HTMLResponse, tags=["AI research"])
def assistant_market_snapshot(
    symbol: str,
    interval: str = Query(default="15m"),
    limit: int = Query(default=100, ge=50, le=500),
) -> HTMLResponse:
    """Serve the live research snapshot as readable HTML for browser-based AI clients."""
    _require_binance_data_access()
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


def _get_binance_analysis_payload(symbol: str, interval: str, limit: int):
    """Shared candle-analysis cache used by the single-timeframe and analyst APIs."""
    _require_binance_data_access()
    def load_candles():
        market = binance_adapter.get_klines(symbol, interval, limit)
        analysis = analyze_candles(market["candles"])
        return {"market": market, "analysis": analysis}

    return _BINANCE_ANALYSIS_CACHE.get_or_create(
        (symbol.strip().upper(), interval, limit), load_candles
    )


@app.get("/api/v1/analysis/binance/{symbol}", tags=["analysis"])
def get_binance_analysis(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=50, le=500),
) -> dict:
    """Calculate deterministic indicators from a short-lived candle snapshot."""
    try:
        payload, cache_status, cache_age = _get_binance_analysis_payload(symbol, interval, limit)
        market = payload["market"]
        return {
            "exchange": market["exchange"], "symbol": market["symbol"],
            "timeframe": market["timeframe"], "source": market["source"],
            "source_url": market["source_url"], "received_at": market["received_at"],
            "data_status": market["data_status"], "live_verified": False,
            "input_candles": len(market["candles"]), "analysis": payload["analysis"],
            "candle_cache_status": cache_status,
            "candle_cache_age_seconds": cache_age,
            "limitations": [
                "Indicators describe the returned historical candle window.",
                "Candle analysis may be served from a 15-second process-local cache; original source and receipt timestamps are preserved.",
                "No trading recommendation or price prediction is produced.",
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
    _require_binance_data_access()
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
    trade_symbols = {"binance": normalized}
    trade_futures = {
        "binance": _ANALYST_FETCH_EXECUTOR.submit(
            _load_analyst_trade, "binance", normalized, quote_currency, binance_adapter, normalized
        ),
    }
    if BYBIT_DATA_ACCESS_ENABLED:
        trade_symbols["bybit"] = normalized
        trade_futures["bybit"] = _ANALYST_FETCH_EXECUTOR.submit(
            _load_analyst_trade, "bybit", normalized, quote_currency, bybit_adapter, normalized
        )
    # Coinbase USD products are not quote-compatible with USDT/BUSD/FDUSD pairs.
    if quote_currency == "USD" and COINBASE_DATA_ACCESS_ENABLED:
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
        "disabled_trade_sources": [
            source for source, enabled in (
                ("bybit", BYBIT_DATA_ACCESS_ENABLED),
                ("coinbase", COINBASE_DATA_ACCESS_ENABLED),
            ) if not enabled
        ],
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
