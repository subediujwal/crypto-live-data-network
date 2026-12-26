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
from collections import deque

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.analysis.indicators import analyze_candles
from app.analysis.candles import continuity_error, ohlc_error, parse_utc_time
from app.analysis.analyst import TIMEFRAMES, build_analyst_report
from app.analysis.market_signal import build_market_signal_report
from app.analysis.coin_comparison import build_coin_comparison
from app.analysis.coin_identity import resolve_coin_identity
from app.analysis.universe_scanner import asset_provider_rank, discover_binance_spot_usdt_pairs, screen_spot_universe, select_asset_universe
from app.analysis.universe_pipeline import analyze_liquidity_shortlist
from app.analysis.scan_coverage import build_scan_coverage
from app.analysis.scanner_backtest import run_walk_forward_backtest
from app.cache import TTLCache
from app.security import AccessControlMiddleware, scanner_owner_session_active
from app.request_budget import GlobalRequestBudgetMiddleware
from app.scanner_auth import (
    ScannerAuthConfigurationError,
    create_scanner_session,
    verify_scanner_owner_password,
    verify_scanner_session,
)
from app.provider_data_use import is_provider_cleared, provider_clearance_report
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter, BinanceFuturesResearchError
from app.exchanges.coinbase import CoinbaseAdapter
from app.exchanges.bybit import BybitAdapter
from app.exchanges.kraken import KrakenAdapter
from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError
from app.exchanges.coinlore import CoinLoreAdapter, CoinLoreDataError
from app.scan_jobs import ActiveScanExists, ScanJobWorker, create_scan_job_store
from app.analysis.futures_scan_job import run_usdm_futures_scan_job
from app.analysis.usdm_futures_backtest import run_usdm_futures_backtest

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
_COIN_COMPARISON_CACHE = TTLCache(ttl_seconds=15, max_entries=128)
BINANCE_DATA_ACCESS_ENABLED = os.getenv("BINANCE_DATA_ACCESS_ENABLED", "false").strip().lower() == "true"

# Bybit is an optional fallback only after separate provider/jurisdiction clearance.
BYBIT_DATA_ACCESS_ENABLED = os.getenv("BYBIT_DATA_ACCESS_ENABLED", "false").strip().lower() == "true"
COINBASE_DATA_ACCESS_ENABLED = os.getenv("COINBASE_DATA_ACCESS_ENABLED", "false").strip().lower() == "true"


def _require_binance_data_access() -> None:
    if not BINANCE_DATA_ACCESS_ENABLED:
        raise HTTPException(
            status_code=503,
            detail={
                "source": "binance",
                "error": "Binance market-data access is disabled pending written clarification for hosted and AI-assisted use.",
                "data_status": "unavailable",
                "provider_access_enabled": False,
                "policy_gate": "provider_terms_review",
            },
        )

@app.middleware("http")
async def provider_data_use_response_gate(request: Request, call_next):
    """Block provider-backed routes and cache hits without explicit data-use clearance."""
    path = request.url.path
    required = None

    if path == "/api/v1/coins/top-market-cap":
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
    elif path.startswith("/api/v1/research/binance-futures/") or path.startswith("/api/v1/scanner/futures/"):
        required = ("binance_futures",)
    elif path in {"/api/v1/research/universe/scan", "/api/v1/research/universe/analyze"}:
        required = ("binance",)
    elif path == "/api/v1/scanner/scan" or path.startswith("/api/v1/scanner/backtest/"):
        required = ("binance",)
    elif path.startswith("/api/v1/scanner/scans/") and "/backtest/" in path:
        required = ("binance_futures",)
    elif path.startswith((
        "/api/v1/analysis/multi-timeframe/",
        "/api/v1/analysis/signal/",
        "/api/v1/research/summary/",
        "/api/v1/research/hourly/",
        "/assistant/market/",
    )):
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
    elif path.startswith("/api/v1/market/kraken/") or path.startswith("/api/v1/candles/kraken/"):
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


UNIVERSE_SCAN_BINANCE_ENABLED = os.getenv("UNIVERSE_SCAN_BINANCE_ENABLED", "false").strip().lower() == "true"
BINANCE_USDM_FUTURES_SCAN_ENABLED = os.getenv("BINANCE_USDM_FUTURES_SCAN_ENABLED", "false").strip().lower() == "true"
BINANCE_USDM_FUTURES_DATA_USE_CLEARED = os.getenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false").strip().lower() == "true"


def _futures_job_results_enabled() -> bool:
    return BINANCE_USDM_FUTURES_SCAN_ENABLED and BINANCE_USDM_FUTURES_DATA_USE_CLEARED


def _require_scanner_owner_route(*, status_code: int = 404, detail="Not found.") -> None:
    """Keep direct route invocation safe while HTTP requests use middleware auth."""
    if os.getenv("APP_ACCESS_MODE", "public").strip().lower() == "private":
        return
    if scanner_owner_session_active():
        return
    raise HTTPException(status_code=status_code, detail=detail)


def _namespaced_scanner_request_key(scanner_type: str, request_key: str | None) -> str | None:
    """Keep idempotency keys unique across Spot and Futures scanner families."""
    if request_key is None:
        return None
    normalized_type = str(scanner_type or "").strip().lower()
    if normalized_type not in {"spot", "binance_usdm_futures"}:
        raise ValueError("Unsupported scanner type for idempotency key.")
    return f"{normalized_type}:{request_key}"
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
ALLOWED_CORS_ORIGINS = [
    "https://new-research-market-dashboard.onrender.com",
    "http://localhost:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Accept", "Content-Type", "Authorization", "Idempotency-Key", "X-Requested-With"],
    expose_headers=["Retry-After"],
    allow_credentials=False,
    max_age=600,
)

class ScannerNoStoreMiddleware:
    """Prevent private scanner job state and errors from being cached."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope.get("type") != "http" or not (
            path == "/api/v1/scanner" or path.startswith("/api/v1/scanner/")
        ):
            await self.app(scope, receive, send)
            return

        async def send_no_store(message):
            if message.get("type") == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() not in (b"cache-control", b"pragma")
                ]
                headers.extend([
                    (b"cache-control", b"no-store"),
                    (b"pragma", b"no-cache"),
                ])
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_no_store)


# Register after CORS so the scanner privacy headers also cover CORS, auth,
# request-budget, validation and handled storage errors.
app.add_middleware(ScannerNoStoreMiddleware)
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

_SCANNER_SESSION_TTL_SECONDS = 30 * 60
_SCANNER_LOGIN_ATTEMPTS: dict[str, deque[float]] = {}
_SCANNER_LOGIN_LOCK = threading.Lock()


def _require_scanner_auth_csrf(request: Request) -> None:
    """Require a same-origin browser action for login and logout."""
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HTTPException(status_code=403, detail="A same-origin authentication action header is required.")
    origin = request.headers.get("Origin")
    host = request.headers.get("Host", "")
    fetch_site = request.headers.get("Sec-Fetch-Site", "").lower()
    if not origin or fetch_site == "cross-site":
        raise HTTPException(status_code=403, detail="Same-origin authentication request required.")
    from urllib.parse import urlsplit
    try:
        parsed = urlsplit(origin)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid authentication Origin.") from exc
    local_http = parsed.scheme == "http" and host.lower().startswith(("localhost", "127.0.0.1"))
    if parsed.netloc.lower() != host.lower() or not (parsed.scheme == "https" or local_http):
        raise HTTPException(status_code=403, detail="Cross-origin authentication requests are not allowed.")


def _prune_scanner_login_attempts(now: float) -> None:
    """Remove expired failed-login timestamps while the caller holds the lock."""
    for key, attempts in list(_SCANNER_LOGIN_ATTEMPTS.items()):
        while attempts and now - attempts[0] >= 60:
            attempts.popleft()
        if not attempts:
            _SCANNER_LOGIN_ATTEMPTS.pop(key, None)


def _scanner_login_rate_limited(client_id: str) -> int:
    """Check the failed-login bucket without counting this request as a failure."""
    now = time.monotonic()
    with _SCANNER_LOGIN_LOCK:
        _prune_scanner_login_attempts(now)
        attempts = _SCANNER_LOGIN_ATTEMPTS.get(client_id)
        if attempts and len(attempts) >= 5:
            return max(1, int(60 - (now - attempts[0]) + 0.999))
    return 0


def _record_scanner_login_failure(client_id: str) -> None:
    """Record only a password verification failure in the bounded client bucket."""
    now = time.monotonic()
    with _SCANNER_LOGIN_LOCK:
        _prune_scanner_login_attempts(now)
        if client_id not in _SCANNER_LOGIN_ATTEMPTS and len(_SCANNER_LOGIN_ATTEMPTS) >= 4096:
            _SCANNER_LOGIN_ATTEMPTS.pop(next(iter(_SCANNER_LOGIN_ATTEMPTS)), None)
        _SCANNER_LOGIN_ATTEMPTS.setdefault(client_id, deque()).append(now)


def _clear_scanner_login_failures(client_id: str) -> None:
    """A successful owner login resets prior failed attempts for this client."""
    with _SCANNER_LOGIN_LOCK:
        _SCANNER_LOGIN_ATTEMPTS.pop(client_id, None)


@app.post("/api/v1/scanner/auth/login", tags=["scanner authentication"])
async def scanner_owner_login(request: Request, response: Response):
    """Issue a short-lived HttpOnly owner cookie after same-origin password verification."""
    _require_scanner_auth_csrf(request)
    client_id = request.client.host if request.client else "unknown"
    retry_after = _scanner_login_rate_limited(client_id)
    if retry_after:
        raise HTTPException(status_code=429, detail="Too many failed sign-in attempts. Retry later.", headers={"Retry-After": str(retry_after)})
    if len(os.getenv("SCANNER_OWNER_PASSWORD", "")) < 16 or len(os.getenv("SCANNER_SESSION_SECRET", "")) < 32:
        raise HTTPException(status_code=503, detail="Scanner owner authentication is not configured.")
    content_length = request.headers.get("Content-Length")
    if content_length and (not content_length.isdigit() or int(content_length) > 2048):
        raise HTTPException(status_code=413, detail="Authentication request is too large.")
    raw_body = bytearray()
    async for chunk in request.stream():
        raw_body.extend(chunk)
        if len(raw_body) > 2048:
            raise HTTPException(status_code=413, detail="Authentication request is too large.")
    try:
        payload = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="A JSON password field is required.") from exc
    if not isinstance(payload, dict) or set(payload) != {"password"} or not isinstance(payload.get("password"), str):
        raise HTTPException(status_code=400, detail="A JSON password field is required.")
    if len(payload["password"]) > 1024:
        raise HTTPException(status_code=400, detail="The owner password is too long.")
    if not verify_scanner_owner_password(payload["password"]):
        _record_scanner_login_failure(client_id)
        raise HTTPException(status_code=401, detail="Incorrect owner password.")
    _clear_scanner_login_failures(client_id)
    try:
        token = create_scanner_session(ttl_seconds=_SCANNER_SESSION_TTL_SECONDS)
    except (ScannerAuthConfigurationError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Scanner owner authentication is not configured.") from exc
    response.set_cookie(
        key="cldn_scanner_session",
        value=token,
        max_age=_SCANNER_SESSION_TTL_SECONDS,
        path="/api/v1/",
        secure=True,
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": True, "expires_in_seconds": _SCANNER_SESSION_TTL_SECONDS}


@app.post("/api/v1/scanner/auth/logout", tags=["scanner authentication"])
def scanner_owner_logout(request: Request, response: Response):
    _require_scanner_auth_csrf(request)
    response.delete_cookie(
        key="cldn_scanner_session",
        path="/api/v1/",
        secure=True,
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": False}


@app.get("/api/v1/scanner/auth/session", tags=["scanner authentication"])
def scanner_owner_session(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    if (
        len(os.getenv("SCANNER_OWNER_PASSWORD", "")) < 16
        or len(os.getenv("SCANNER_SESSION_SECRET", "")) < 32
    ):
        raise HTTPException(
            status_code=503,
            detail={
                "error": "scanner_owner_auth_not_configured",
                "message": "Scanner owner sign-in is not configured. The public dashboard remains available; scanner access is disabled.",
            },
        )
    authenticated = verify_scanner_session(
        request.cookies.get("cldn_scanner_session"),
        secret=os.getenv("SCANNER_SESSION_SECRET", ""),
    )
    return {"authenticated": authenticated, "expires_in_seconds": _SCANNER_SESSION_TTL_SECONDS if authenticated else 0}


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
    status_code = 503 if exc.status_code in (418, 429) else 502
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


@app.get("/api/v1/ready", tags=["system"])
def readiness() -> dict:
    """Report whether the configured scan-job storage backend is reachable."""
    store = _scan_job_store
    if store is None:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "component": "scan_job_storage"},
        )
    try:
        if not store.check_ready():
            raise RuntimeError("storage readiness probe returned no result")
    except Exception:
        # Never expose DSNs, credentials, or driver exception details.
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "component": "scan_job_storage"},
        ) from None
    return {
        "status": "ready",
        "component": "scan_job_storage",
        "storage_backend": os.getenv("SCAN_JOB_STORAGE", "sqlite").strip().lower(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


HOURLY_RESEARCH_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
HOURLY_RESEARCH_CANDLES = 100
_hourly_research_lock = threading.Lock()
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


def _generate_hourly_research_snapshot() -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    reports, errors = [], []
    for symbol in HOURLY_RESEARCH_SYMBOLS:
        try:
            reports.append(get_research_summary(symbol, interval="1h", limit=HOURLY_RESEARCH_CANDLES))
        except HTTPException as exc:
            detail = exc.detail
            message = detail.get("error", str(detail)) if isinstance(detail, dict) else str(detail)
            errors.append({
                "symbol": symbol, "error": message,
                "details": detail if isinstance(detail, dict) else None,
                "data_status": "unavailable",
            })
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc), "data_status": "unavailable"})
    generated_at = datetime.now(timezone.utc).isoformat()
    status = "completed" if reports and not errors else "partial" if reports else "unavailable"
    sources = sorted({
        str(item.get("candle_window", {}).get("exchange", "unknown"))
        for item in reports
    })
    fallback_used = any(item.get("request", {}).get("fallback_used") is True for item in reports)
    cache_ttl = 3600 if status == "completed" else 300 if status == "partial" else 60
    return {
        "schema_version": "1.0",
        "report_type": "hourly_market_research",
        "generation_mode": "on_demand_hourly_cache",
        "status": status,
        "started_at": started_at,
        "generated_at": generated_at,
        "scheduled_interval_hours": 1,
        "cache_ttl_seconds": cache_ttl,
        "source": "Binance Spot primary with Bybit Spot fallback; each report preserves its actual venue.",
        "sources": sources,
        "fallback_used": fallback_used,
        "coverage": list(HOURLY_RESEARCH_SYMBOLS),
        "timeframe": "1h",
        "requested_candles": HOURLY_RESEARCH_CANDLES,
        "reports": reports,
        "errors": errors,
        "limitations": [
            "The dashboard generates this snapshot on demand and caches it for up to one hour when all markets succeed; partial or unavailable snapshots retry sooner.",
            "Render Free sleep/restart clears the process-local cache. A new snapshot is generated when the service is awake and the dashboard requests it.",
            "Binance Spot is the primary candle source; failed intervals may use Bybit Spot as a separately attributed fallback. Venue identity is preserved per market.",
            "Trade observations are included only when they belong to the same exchange as the candle window; a Binance trade is never combined with Bybit candles.",
            "Indicators describe historical OHLCV candles and are not predictions or trading instructions. Candle data is never latest-trade verification.",
        ],
    }


@app.get("/api/v1/research/hourly/{report_name}", tags=["AI research"])
def get_hourly_research_report(report_name: str, force: bool = Query(default=False)) -> dict:
    """Return an on-demand cached report; forced regeneration is limited to one per five minutes."""
    if report_name not in {"latest", "history"}:
        raise HTTPException(status_code=404, detail="Unknown research report.")
    if report_name == "history":
        with _hourly_research_lock:
            return {
                "schema_version": "1.0", "retention_runs": 24,
                "reports": list(_hourly_research_history[-24:]),
                "storage": "process_local",
                "limitations": ["History is process-local and is cleared when the free service restarts or sleeps."],
            }

    if force:
        _require_scanner_owner_route(status_code=403, detail="Forced report regeneration requires owner authentication.")

    with _hourly_research_lock:
        now = time.monotonic()
        cached_report = _hourly_research_cache.get("report")
        cached_at = _hourly_research_cache.get("cached_at", 0.0)
        if cached_report is not None:
            age = max(0.0, now - cached_at)
            ttl = int(cached_report.get("cache_ttl_seconds", 3600))
            if age < ttl and not force:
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




@app.get("/api/v1/research/binance-futures/{symbol}", tags=["AI research"])
def get_binance_futures_research(
    symbol: str,
    response: Response,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=30, le=500),
) -> dict:
    """Fetch a cached, read-only USD-M Futures market research snapshot on demand."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    _require_scanner_owner_route(status_code=404)
    if not _futures_job_results_enabled():

        raise HTTPException(status_code=503, detail={
            "status": "provider_access_disabled",
            "message": (
                "Binance USD-M Futures research is disabled. Enable only in private owner mode "
                "after written data-use/hosting clearance."
            ),
            "upstream_request_performed": False,
        })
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
        "provider_access_flags": {
            "binance_spot_enabled": BINANCE_DATA_ACCESS_ENABLED,
            "bybit_spot_fallback_enabled": BYBIT_DATA_ACCESS_ENABLED,
            "universe_scan_binance_enabled": UNIVERSE_SCAN_BINANCE_ENABLED,
            "note": "Local access switches are not provider permission or upstream connectivity checks.",
        },
        "data_use_gate_enforced": True,
        "provider_data_use": provider_clearance_report(),
        "sources": [
            {"exchange": "binance", "access_enabled": BINANCE_DATA_ACCESS_ENABLED, "status": "configured_not_checked", "live_verified": False,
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
             "available_data": ["top_10000_market_cap_rankings", "aggregated_usd_prices", "daily_ohlcv"],
             "data_shape": {"daily_ohlcv": True, "intraday_ohlcv": False, "intraday_observations_are_ohlc": False},
             "limitations": ["Keyless API; CoinLore documents free personal and commercial use with visible attribution.", "No monthly quota; fair-use guidance recommends about one request per second and caching.", "Market snapshots refresh every few minutes; dashboard refreshes every five minutes.", "Aggregated prices are not exchange-specific trades.", "CoinLore intraday observations are price points, not OHLCV candles."]},
            {"exchange": "bybit", "access_enabled": BYBIT_DATA_ACCESS_ENABLED, "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "linear_derivatives_tickers", "inverse_derivatives_tickers", "spot_ohlcv_klines"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kline timestamps are candle bucket boundaries, not latest-trade timestamps.", "Bybit Spot candles are used only as a separately attributed fallback when Binance candles fail.", "Only markets listed on Bybit are available."]},
            {"exchange": "kraken", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "best_bid_ask", "24h_volume"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kraken uses venue-native pair identifiers such as XBTUSD."]},
        ],
        "message": "Four spot/venue adapters, one Binance USD-M Futures research adapter, and two aggregated global asset-data providers are configured. This endpoint does not probe upstream connectivity.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/coin-comparison/{coin_id}/bitcoin", tags=["coin comparison"])
def get_coin_bitcoin_comparison(
    coin_id: str,
    response: Response,
    interval: str = Query(default="1h", pattern="^(5m|15m|1h|4h|1d|7d|30d)$"),
) -> dict:
    """Compare a supported, uniquely identified asset with BTC using matched Binance Spot candles."""
    response.headers["Cache-Control"] = "public, max-age=5"
    requested_identifier = str(coin_id or "").strip()
    identity = resolve_coin_identity(requested_identifier)
    if identity is None:
        raise HTTPException(status_code=409, detail={
            "status": "unavailable", "reason": "asset_resolution_failed",
            "error": "Identifier is not in the verified CoinLore/CoinPaprika/Binance mapping.",
        })
    coin_id = identity["coinlore_id"]
    candle_interval = "1d" if interval in ("7d", "30d") else interval
    candle_limit = 40 if candle_interval == "1d" else 500

    def load_comparison():
        try:
            profile = coinlore_adapter.get_coin_research(coin_id)
            quote_section = profile.get("sections", {}).get("quote", {})
            quote = quote_section.get("data") if isinstance(quote_section, dict) else {}
            if isinstance(quote, list):
                quote = quote[0] if quote and isinstance(quote[0], dict) else {}
            if not isinstance(quote, dict):
                quote = {}
            symbol = str(quote.get("symbol") or "").strip().upper()
            name = str(quote.get("name") or "").strip()
            if (
                str(quote.get("id") or "") != coin_id
                or symbol != identity["symbol"]
                or name.casefold() != identity["coinlore_name"].casefold()
            ):
                raise HTTPException(status_code=409, detail={
                    "status": "unavailable", "reason": "asset_resolution_failed",
                    "error": "CoinLore profile ID/name/symbol does not match the explicit identity mapping.",
                    "coin_id": coin_id, "profile_id": str(quote.get("id") or ""),
                    "symbol": symbol, "name": name,
                })
            # Numeric CoinLore ID lookup is exact; do not use capped ticker search.
            exact_result = coinlore_adapter.get_directory(search=coin_id, page=1, limit=1)
            exact_rows = exact_result.get("coins", []) if isinstance(exact_result, dict) else []
            if (
                not isinstance(exact_rows, list) or len(exact_rows) != 1
                or str(exact_rows[0].get("id") or "") != coin_id
                or str(exact_rows[0].get("symbol") or "").strip().upper() != identity["symbol"]
                or str(exact_rows[0].get("name") or "").strip().casefold() != identity["coinlore_name"].casefold()
            ):
                raise HTTPException(status_code=409, detail={
                    "status": "unavailable", "reason": "asset_resolution_failed",
                    "error": "Exact numeric CoinLore lookup did not confirm the mapped ID/name/symbol tuple.",
                    "coin_id": coin_id,
                })
            btc_id = "90"
            if symbol != "BTC":
                btc_result = coinlore_adapter.get_directory(search=btc_id, page=1, limit=1)
                btc_rows = btc_result.get("coins", []) if isinstance(btc_result, dict) else []
                if (
                    not isinstance(btc_rows, list) or len(btc_rows) != 1
                    or str(btc_rows[0].get("id") or "") != btc_id
                    or str(btc_rows[0].get("symbol") or "").strip().upper() != "BTC"
                    or str(btc_rows[0].get("name") or "").strip().casefold() != "bitcoin"
                ):
                    raise HTTPException(status_code=503, detail={
                        "status": "unavailable", "reason": "bitcoin_identity_unavailable",
                        "error": "The canonical Bitcoin CoinLore identity could not be verified.",
                    })
            server_time_ms = binance_adapter.get_server_time_ms(force_refresh=True)
            if isinstance(server_time_ms, bool) or not isinstance(server_time_ms, int) or server_time_ms <= 0:
                raise ExchangeDataError("Binance server time is unavailable or invalid.")
            server_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc)
            coin_pair = identity["binance_pair"]
            coin_market = binance_adapter.get_klines(
                coin_pair, candle_interval, candle_limit, server_time_ms=server_time_ms
            )
            btc_market = coin_market if symbol == "BTC" else binance_adapter.get_klines(
                "BTCUSDT", candle_interval, candle_limit, server_time_ms=server_time_ms
            )
            result = build_coin_comparison(
                coin_market, btc_market, interval=candle_interval,
                score_horizon=interval if interval in ("7d", "30d") else None,
                now=server_time,
            )
            result["server_time_timestamp"] = server_time.isoformat()
            result.update({
                "coin": {
                    "id": coin_id, "name": name, "symbol": symbol,
                    "pair": coin_pair, "coinpaprika_id": identity["coinpaprika_id"],
                },
                "identity_mapping_verified": True,
                "requested_identifier": requested_identifier,
                "bitcoin": {"id": btc_id, "name": "Bitcoin", "symbol": "BTC", "pair": "BTCUSDT"},
                "requested_timeframe": interval, "candle_interval": candle_interval,
                "timeframe_note": (
                    "7d/30d are lookback horizons over completed daily candles."
                    if interval in ("7d", "30d") else None
                ),
                "cache_status": "fresh",
                "limitations": result.get("limitations", []) + [
                    "Pair coverage is intentionally limited to uniquely verified BTC, ETH, BNB, XRP and SOL identities on Binance Spot USDT.",
                    "CoinLore aggregate quote metrics are not mixed into venue-native comparison candles.",
                    "The 0–100 relative-strength score is an evidence weight, not a probability of profit.",
                ],
            })
            return result
        except HTTPException:
            raise
        except (CoinLoreDataError, ExchangeDataError) as exc:
            status = 429 if getattr(exc, "status_code", None) == 429 else 503
            raise HTTPException(status_code=status, detail={
                "error": str(exc), "data_status": "unavailable",
                "source": "coinlore_or_binance",
                "upstream_status": getattr(exc, "status_code", None),
                "retry_after": getattr(exc, "retry_after", None),
            }) from exc

    try:
        payload, cache_status, cache_age = _COIN_COMPARISON_CACHE.get_or_create(
            (requested_identifier, interval), load_comparison
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    payload["cache_status"] = cache_status
    payload["cache_age_seconds"] = cache_age
    return payload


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


@app.get("/api/v1/coins/resolve", tags=["global asset directory"])
def resolve_coin_directory_identity(
    symbol: str = Query(..., min_length=1, max_length=32),
    name: str = Query(..., min_length=1, max_length=160),
) -> dict:
    """Resolve a provider row through the complete CoinLore ID/name/symbol catalogue."""
    try:
        return coinlore_adapter.resolve_directory_identity(symbol=symbol, name=name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={
            "status": "unavailable", "reason": "asset_resolution_failed",
            "error": str(exc),
        }) from exc
    except CoinLoreDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "source": "coinlore", "status": "unavailable", "error": str(exc),
            "upstream_status": exc.status_code, "retry_after": exc.retry_after,
        }, headers=headers) from exc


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
    except HTTPException as exc:
        if exc.status_code in (429, 502, 503, 504):
            detail = exc.detail
            failure = {
                "timeframes": [],
                "market_observation_error": (
                    detail.get("error") or str(detail)
                    if isinstance(detail, dict) else str(detail)
                ),
                "restricted_provider": bool(
                    isinstance(detail, dict) and any(
                        isinstance(row, dict) and row.get("restricted_provider") is True
                        for row in detail.get("results", [])
                    )
                ),
            }
            return build_market_signal_report(normalized, failure)
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc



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
            fallback_upstream_detail = getattr(primary_error, "response_detail", None)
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
                        "upstream_detail": getattr(primary_error, "response_detail", None),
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
                        "upstream_detail": getattr(primary_error, "response_detail", None),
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
                                "upstream_detail": getattr(primary_error, "response_detail", None),
                                "retry_after": primary_error.retry_after},
                    "bybit": {"error": str(fallback_error), "upstream_status": fallback_error.status_code,
                              "upstream_detail": getattr(fallback_error, "response_detail", None),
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
                "upstream_detail": getattr(exc, "response_detail", None),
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
    """Return a bounded, owner-only five-timeframe research report; never place orders."""
    _require_scanner_owner_route(
        status_code=403,
        detail={
            "error": "scanner_owner_auth_required",
            "message": "The five-timeframe analyst API requires an authenticated owner session.",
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
    middleware = _find_request_budget_middleware(request.app)
    if middleware is None:
        raise HTTPException(status_code=503, detail="Request budget metrics are unavailable.")
    return JSONResponse(
        content=middleware.snapshot(),
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/v1/research/universe/scan", tags=["market universe"])
def scan_market_universe(
    quote_asset: str = Query(default="USDT", min_length=2, max_length=10),
    min_quote_volume: float = Query(default=1_000_000, gt=0, le=1_000_000_000_000),
    min_market_cap_usd: float | None = Query(default=None, gt=0, le=1_000_000_000_000_000),
    max_candidates: int = Query(default=100, ge=1, le=500),
    universe_limit: int = Query(default=10_000, ge=1, le=10_000),
) -> dict:
    """Screen a provider-rank-ordered slice of at most 10,000 CoinLore identities.

    This endpoint is owner-only and provider-disabled by default. It fetches the
    lightweight global identity catalogue once per 24h cache window and never
    triggers the expensive 100-page Top 10,000 refresh.
    """
    if not BINANCE_DATA_ACCESS_ENABLED or not UNIVERSE_SCAN_BINANCE_ENABLED:
        raise HTTPException(status_code=503, detail={
            "status": "provider_access_disabled",
            "provider": "binance_spot",
            "message": (
                "Universe screening against Binance is disabled until the owner "
                "has resolved provider permission and explicitly enables "
                "BINANCE_DATA_ACCESS_ENABLED and UNIVERSE_SCAN_BINANCE_ENABLED."
            ),
            "live_scan_performed": False,
        })

    scan_started_at = datetime.now(timezone.utc).isoformat()
    try:
        catalogue = coinlore_adapter.get_asset_catalogue()
    except CoinLoreDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "status": "asset_catalogue_unavailable",
            "provider": "coinlore",
            "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after,
            "live_scan_performed": False,
        }, headers=headers) from exc

    raw_assets = catalogue.get("assets")
    if (
        not isinstance(raw_assets, list)
        or not raw_assets
        or catalogue.get("catalogue_count") != len(raw_assets)
    ):
        raise HTTPException(status_code=503, detail={
            "status": "asset_catalogue_incomplete",
            "message": "CoinLore did not return a validated non-empty global asset identity catalogue.",
            "discovered_asset_count": len(raw_assets) if isinstance(raw_assets, list) else 0,
            "live_scan_performed": False,
        })
    raw_count = catalogue.get("catalogue_raw_count")
    invalid_rows = catalogue.get("invalid_rows")
    duplicate_ids = catalogue.get("duplicate_ids")
    count_values = (raw_count, invalid_rows, duplicate_ids)
    count_metadata_complete = all(
        isinstance(value, int) and not isinstance(value, bool) and value >= 0
        for value in count_values
    ) and raw_count == len(raw_assets) + invalid_rows + duplicate_ids
    if not count_metadata_complete:
        raise HTTPException(status_code=503, detail={
            "status": "catalogue_count_accounting_invalid",
            "message": (
                "CoinLore raw rows must reconcile exactly to unique identities, "
                "invalid rows and duplicate provider IDs. No venue request was made."
            ),
            "live_scan_performed": False,
        })

    catalogue_received_at = catalogue.get("received_at")
    discovered_asset_count = len(raw_assets)
    selected_assets = select_asset_universe(raw_assets, limit=universe_limit)
    selected_asset_count = len(selected_assets)
    ranked_selected_count = sum(
        1 for asset in selected_assets if asset_provider_rank(asset) is not None
    )
    assets = [
        {**asset, "identity_received_at": catalogue_received_at}
        for asset in selected_assets
    ]

    try:
        venue_snapshot = binance_adapter.get_spot_universe_snapshot()
        report = screen_spot_universe(
            assets,
            venue_snapshot.get("markets", []),
            venue_snapshot.get("tickers", []),
            venue="binance",
            quote_asset=quote_asset,
            min_quote_volume=min_quote_volume,
            min_market_cap_usd=min_market_cap_usd,
            max_candidates=max_candidates,
            snapshot_received_at=venue_snapshot.get("received_at"),
        )
        pair_universe = discover_binance_spot_usdt_pairs(
            venue_snapshot.get("markets", []),
            venue_snapshot.get("tickers", []),
            quote_asset=quote_asset,
            max_pairs=10_000,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        status = exc.status_code if exc.status_code in (403, 418, 429, 451) else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "status": "venue_snapshot_unavailable",
            "provider": "binance_spot",
            "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after,
            "live_scan_performed": False,
        }, headers=headers) from exc

    report["asset_universe"] = {
        "source": catalogue.get("source"),
        "source_url": catalogue.get("source_url"),
        "discovered_asset_count": catalogue.get("catalogue_count"),
        "raw_asset_row_count": catalogue.get("catalogue_raw_count"),
        "invalid_identity_rows": catalogue.get("invalid_rows"),
        "duplicate_provider_ids": duplicate_ids,
        "count_metadata_complete": count_metadata_complete,
        "selected_asset_count": selected_asset_count,
        "screened_asset_count": report["counts"]["assets_requested"],
        "universe_limit": universe_limit,
        "truncated_asset_count": max(0, discovered_asset_count - selected_asset_count),
        "ranked_selected_count": ranked_selected_count,
        "unranked_selected_count": selected_asset_count - ranked_selected_count,
        "received_at": catalogue_received_at,
        "cache_status": catalogue.get("cache_status"),
        "cache_age_seconds": catalogue.get("cache_age_seconds"),
        "data_status": catalogue.get("data_status"),
    }
    report["scan_started_at"] = scan_started_at
    report["binance_pair_universe"] = pair_universe
    report["venue_snapshot"] = {
        "source": venue_snapshot.get("source"),
        "market_source_url": venue_snapshot.get("market_source_url"),
        "ticker_source_url": venue_snapshot.get("ticker_source_url"),
        "received_at": venue_snapshot.get("received_at"),
        "cache_status": venue_snapshot.get("cache_status"),
        "cache_age_seconds": venue_snapshot.get("cache_age_seconds"),
        "request_count": venue_snapshot.get("request_count"),
        "data_status": venue_snapshot.get("data_status"),
    }
    report["scan_completed_at"] = datetime.now(timezone.utc).isoformat()
    report["coverage_contract"] = build_scan_coverage(
        report, requested_limit=universe_limit, min_quote_volume=min_quote_volume,
        min_market_cap_usd=min_market_cap_usd,
    )
    report["api_contract"] = {
        "endpoint": "/api/v1/research/universe/scan",
        "access": "private_mode_only",
        "provider_access_default": "disabled",
        "asset_universe": "full_coinlore_global_identity_catalogue_ranked_and_capped_at_10000",
        "venue_pair_universe": "direct_binance_exchange_info_trading_spot_quote_asset_pairs",
        "eligible_venue_pair_count": pair_universe["eligible_pairs_discovered"],
        "maximum_universe_size": 10_000,
        "venue": "binance_spot",
        "execution_enabled": False,
        "deep_technical_analysis": "not_run",
    }
    return report


def _select_ranked_directional_candidates(results, limit: int = 3) -> list[dict]:
    """Reserve final-verification slots for validated directional research candidates."""
    if not isinstance(results, list):
        return []
    eligible = [
        candidate for candidate in results
        if isinstance(candidate, dict)
        and (candidate.get("technical_analysis") or {}).get("status") == "ranked"
        and (candidate.get("technical_analysis") or {}).get("directional_research_bias")
        in ("bullish", "bearish")
    ]
    return eligible[:limit]


def scan_binance_pair_universe(*, quote_asset: str = "USDT", universe_limit: int = 10_000) -> dict:
    """Discover active Binance Spot quote pairs without third-party coin catalogues."""
    if not BINANCE_DATA_ACCESS_ENABLED or not UNIVERSE_SCAN_BINANCE_ENABLED:
        raise HTTPException(status_code=503, detail={
            "status": "provider_access_disabled",
            "provider": "binance_spot",
            "message": "Binance universe scanning remains disabled until provider-use permission is resolved and the owner enables both Binance scanner flags.",
            "live_scan_performed": False,
        })
    if isinstance(universe_limit, bool) or not isinstance(universe_limit, int) or not 1 <= universe_limit <= 10_000:
        raise HTTPException(status_code=422, detail="universe_limit must be between 1 and 10000.")
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        venue_snapshot = binance_adapter.get_spot_universe_snapshot()
        pair_universe = discover_binance_spot_usdt_pairs(
            venue_snapshot.get("markets", []),
            venue_snapshot.get("tickers", []),
            quote_asset=quote_asset,
            max_pairs=universe_limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        status = exc.status_code if exc.status_code in (403, 418, 429, 451) else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "status": "binance_pair_universe_unavailable",
            "provider": "binance_spot",
            "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after,
            "live_scan_performed": False,
        }, headers=headers) from exc
    received_at = venue_snapshot.get("received_at")
    candidates = [
        {
            **pair,
            "asset_id": pair.get("base_asset"),
            "name": pair.get("base_asset"),
            "venue": "binance",
            "liquidity_rank": index,
            "ticker_snapshot_received_at": received_at,
        }
        for index, pair in enumerate(pair_universe.get("pairs", []), start=1)
        if isinstance(pair, dict)
    ]
    return {
        "schema_version": "1.0",
        "status": "discovered",
        "scan_started_at": started_at,
        "scan_completed_at": datetime.now(timezone.utc).isoformat(),
        "quote_asset": quote_asset.strip().upper(),
        "source": "Binance Spot exchangeInfo + 24h ticker",
        "venue_snapshot": {
            "provider": "binance_spot",
            "received_at": received_at,
            "market_rows_received": pair_universe.get("market_rows_received"),
        },
        "binance_pair_universe": pair_universe,
        "candidates": candidates,
        "counts": {
            "eligible_pairs": pair_universe.get("eligible_pairs_discovered"),
            "returned_candidates": len(candidates),
            "pairs_with_ticker": pair_universe.get("pairs_with_ticker"),
            "pairs_without_ticker": pair_universe.get("pairs_without_ticker"),
        },
    }

def _analyze_market_universe_impl(
    quote_asset: str,
    min_quote_volume: float,
    min_market_cap_usd: float | None,
    max_deep_candidates: int,
    universe_limit: int,
    *,
    job_checkpoint: dict | None = None,
    checkpoint_callback=None,
) -> dict:
    """Run global identity discovery, venue liquidity screening and bounded 15m/1h/4h/1d analysis.

    The scanner uses only Binance exchangeInfo and ticker metadata for its pair
    universe. It does not depend on third-party coin catalogues. This endpoint
    never creates BUY/SELL signals.
    """
    saved_checkpoint = job_checkpoint if isinstance(job_checkpoint, dict) else {}
    if min_market_cap_usd is not None:
        raise HTTPException(status_code=422, detail="Market-cap filtering is unavailable in the Binance-native scanner; no third-party market-cap provider is queried.")
    if job_checkpoint is not None:
        if not BINANCE_DATA_ACCESS_ENABLED or not UNIVERSE_SCAN_BINANCE_ENABLED:
            raise HTTPException(status_code=503, detail={
                "status": "provider_access_disabled",
                "message": "Scanner provider access was disabled before this queued job could run or resume.",
                "live_scan_performed": False,
            })
    saved_scan = saved_checkpoint.get("scan_snapshot")
    if isinstance(saved_scan, dict) and isinstance(saved_scan.get("candidates"), list) and isinstance(saved_scan.get("binance_pair_universe"), dict):
        scan = saved_scan
    else:
        scan = scan_binance_pair_universe(
            quote_asset=quote_asset,
            universe_limit=universe_limit,
        )
        if checkpoint_callback is not None:
            checkpoint_callback({
                "schema_version": 1,
                "current_stage": "deep_analysis",
                "scan_id": saved_checkpoint.get("scan_id"),
                "scan_snapshot": scan,
                "completed_results": [],
            }, {"stage": "deep_analysis", "completed": 0, "total": max_deep_candidates})
    pair_universe = scan.get("binance_pair_universe") if isinstance(scan, dict) else None
    pair_rows = pair_universe.get("pairs") if isinstance(pair_universe, dict) else None
    if isinstance(pair_rows, list):
        candidates = [
            {
                **pair,
                "asset_id": pair.get("base_asset"),
                "name": pair.get("base_asset"),
                "venue": "binance",
                "liquidity_rank": index,
                "ticker_snapshot_received_at": (scan.get("venue_snapshot") or {}).get("received_at"),
            }
            for index, pair in enumerate(pair_rows, start=1)
            if isinstance(pair, dict)
        ]
    else:
        candidates = scan.get("candidates") if isinstance(scan, dict) else []
    if not isinstance(candidates, list):
        candidates = []
    candle_bundles: dict[str, list[dict]] = {}
    candle_bundles_lock = threading.Lock()
    provider_halted = threading.Event()
    provider_halt_details = {"status": None, "reason": None, "retry_after": None}

    def unavailable_row(symbol: str, interval: str, message: str) -> dict:
        return {
            "exchange": "binance",
            "symbol": symbol,
            "timeframe": interval,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "completion_time_reference": "unavailable",
            "completion_time_timestamp": None,
            "candles": [],
            "data_status": "unavailable",
            "live_verified": False,
            "error": message,
        }

    def fetch_timeframes(symbol: str, *, store_bundle: bool = True) -> list[dict]:
        """Fetch completed candles using the adapter’s short-lived cached exchange-time reference."""
        rows = []
        for interval in ("15m", "1h", "4h", "1d"):
            if provider_halted.is_set():
                rows.append(unavailable_row(
                    symbol, interval,
                    "Binance provider circuit breaker is open; no further upstream requests were sent."
                ))
                continue
            try:
                server_time_ms = binance_adapter.get_server_time_ms()
            except ExchangeDataError as exc:
                if exc.status_code in (403, 418, 429, 451):
                    provider_halt_details.update({"status": exc.status_code, "reason": str(exc), "retry_after": exc.retry_after})
                    provider_halted.set()
                rows.append(unavailable_row(
                    symbol, interval, f"Binance exchange server time unavailable: {exc}"
                ))
                continue
            try:
                candle_payload = binance_adapter.get_klines(
                    symbol, interval, limit=201, server_time_ms=server_time_ms
                )
                if not isinstance(candle_payload, dict):
                    rows.append(unavailable_row(
                        symbol, interval, "Binance returned no usable candle payload."
                    ))
                    continue
                candle_row = dict(candle_payload)
                candles = candle_row.get("candles") or []
                if not isinstance(candles, list):
                    rows.append(unavailable_row(
                        symbol, interval, "Binance returned no valid candle list."
                    ))
                    continue
                # Copy the mapping before replacing its candle list: adapters may
                # return a cached/shared dictionary that must remain immutable.
                candle_row["candles"] = [
                    candle for candle in candles
                    if isinstance(candle, dict) and candle.get("is_closed") is True
                ][-200:]
                rows.append(candle_row)
            except ExchangeDataError as exc:
                if exc.status_code in (403, 418, 429, 451):
                    provider_halt_details.update({"status": exc.status_code, "reason": str(exc), "retry_after": exc.retry_after})
                    provider_halted.set()
                rows.append(unavailable_row(
                    symbol, interval, f"Binance {interval} candles unavailable: {exc}"
                ))
        if store_bundle:
            with candle_bundles_lock:
                candle_bundles[symbol] = rows
        return rows

    def refetch_verification_timeframes(symbol: str) -> list[dict]:
        """Independently refetch candles immediately before final verification."""
        return fetch_timeframes(symbol, store_bundle=False)

    try:
        saved_results = saved_checkpoint.get("completed_results")
        if not isinstance(saved_results, list):
            saved_results = []

        selected_candidates = candidates[:max_deep_candidates]
        selected_symbols = {str(row.get("symbol") or "").strip().upper() for row in selected_candidates if isinstance(row, dict)}
        all_results_by_symbol = {
            str(row.get("symbol") or "").strip().upper(): row
            for row in saved_results
            if isinstance(row, dict) and str(row.get("symbol") or "").strip().upper() in selected_symbols
        }
        all_errors = []
        aggregate_invalid = 0
        aggregate_duplicates = 0
        scan_started = datetime.now(timezone.utc).isoformat()
        pending_symbols = selected_symbols - set(all_results_by_symbol)
        benchmark_timeframes = fetch_timeframes("BTCUSDT", store_bundle=False) if pending_symbols else []
        batch_size = 500
        batch_count = (len(selected_candidates) + batch_size - 1) // batch_size
        scan_id = saved_checkpoint.get("scan_id")

        def persist_candidate_progress(partial_results, partial_errors):
            if checkpoint_callback is None:
                return
            merged = dict(all_results_by_symbol)
            for row in partial_results:
                if isinstance(row, dict) and row.get("symbol"):
                    merged[str(row["symbol"]).strip().upper()] = row
            merged_errors = all_errors + list(partial_errors)
            checkpoint_callback({
                "schema_version": 1,
                "current_stage": "deep_analysis",
                "scan_id": scan_id,
                "scan_snapshot": scan,
                "completed_results": list(merged.values()),
            }, {
                "stage": "deep_analysis",
                "completed": len(merged) + len(merged_errors),
                "total": len(selected_candidates),
            })

        for offset in range(0, len(selected_candidates), batch_size):
            chunk = selected_candidates[offset:offset + batch_size]
            chunk_symbols = {str(row.get("symbol") or "").strip().upper() for row in chunk if isinstance(row, dict)}
            chunk_completed = [row for symbol, row in all_results_by_symbol.items() if symbol in chunk_symbols]
            chunk_result = analyze_liquidity_shortlist(
                chunk,
                fetch_timeframes,
                benchmark_timeframes=benchmark_timeframes,
                max_candidates=len(chunk),
                max_workers=2,
                min_quote_volume=min_quote_volume,
                completed_results=chunk_completed,
                progress_callback=persist_candidate_progress if checkpoint_callback is not None else None,
            )
            if scan_id is None:
                scan_id = chunk_result.get("scan_id")
            aggregate_invalid += chunk_result.get("accounting", {}).get("invalid_candidates", 0)
            aggregate_duplicates += chunk_result.get("accounting", {}).get("duplicate_symbols", 0)
            for row in chunk_result.get("results", []):
                if isinstance(row, dict) and row.get("symbol"):
                    all_results_by_symbol[str(row["symbol"]).strip().upper()] = row
            all_errors.extend(chunk_result.get("errors", []))
            persist_candidate_progress(list(all_results_by_symbol.values()), [])

        deep_results = sorted(
            all_results_by_symbol.values(),
            key=lambda row: (
                row.get("ranking_score") is None,
                -(float(row.get("ranking_score") or 0.0)),
                str(row.get("symbol") or ""),
            ),
        )
        truncated_candidates = max(0, len(candidates) - len(selected_candidates))
        deep_status = "completed" if not all_errors and not truncated_candidates and len(deep_results) == len(selected_candidates) else "partial" if deep_results else "failed"
        deep = {
            "schema_version": "1.0",
            "report_type": "universe_technical_screen",
            "scan_id": scan_id,
            "status": deep_status,
            "started_at": scan_started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "accounting": {
                "candidates_received": len(candidates),
                "invalid_candidates": aggregate_invalid,
                "duplicate_symbols": aggregate_duplicates,
                "unique_ranked_candidates": len(candidates) - aggregate_invalid - aggregate_duplicates,
                "selected_for_deep_analysis": len(selected_candidates),
                "truncated_candidates": truncated_candidates,
                "deep_analyses_succeeded": len(deep_results),
                "deep_analyses_failed": len(all_errors),
                "signal_count": 0,
            },
            "execution": {"bounded": True, "max_workers": 2, "batch_size": batch_size, "batch_count": batch_count},
            "results": deep_results,
            "errors": sorted(all_errors, key=lambda row: str(row.get("symbol") or "")),
            "limitations": [
                "All eligible Binance Spot pairs are processed in sequential bounded batches, up to the configured max_deep_candidates cap.",
                "A scan is partial when the universe exceeds the cap, provider requests fail, or required completed candles are unavailable.",
                "No orders are created or submitted.",
            ],
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if checkpoint_callback is not None:
        checkpoint_callback({
            "schema_version": 1,
            "current_stage": "final_verification",
            "scan_id": saved_checkpoint.get("scan_id"),
            "scan_snapshot": scan,
            "completed_results": deep.get("results", []),
        }, {"stage": "final_verification", "completed": 0, "total": 3})

    # Final verification is deliberately restricted to the three highest
    # technical-ranked candidates and requires a fresh same-venue trade event.
    final_candidates = _select_ranked_directional_candidates(deep.get("results", []), limit=3)
    final_checked_count = 0
    for candidate in final_candidates:
        symbol = str(candidate.get("symbol") or "").strip().upper()
        technical = candidate.get("technical_analysis") or {}
        bias = technical.get("directional_research_bias")
        if technical.get("status") != "ranked" or bias not in ("bullish", "bearish"):
            candidate["final_verification"] = {
                "symbol": symbol,
                "signal": "HOLD",
                "research_status": "not_eligible_for_final_trade_check",
                "is_trading_signal": False,
                "execution_enabled": False,
                "data_quality": {
                    "reasons": technical.get("hold_reasons") or [
                        "Technical screening did not establish a validated directional bias."
                    ]
                },
            }
            continue

        final_checked_count += 1
        timeframe_rows = refetch_verification_timeframes(symbol)
        final_timeframes = []
        for interval in ("15m", "1h", "4h", "1d"):
            source_row = next(
                (row for row in timeframe_rows
                 if isinstance(row, dict) and row.get("timeframe") == interval),
                None,
            )
            candles = source_row.get("candles") if isinstance(source_row, dict) else None
            analysis = None
            if isinstance(candles, list):
                try:
                    analysis = analyze_candles(candles)
                except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
                    analysis = None
            final_timeframes.append({
                "timeframe": interval,
                "exchange": source_row.get("exchange") if isinstance(source_row, dict) else None,
                "symbol": source_row.get("symbol") if isinstance(source_row, dict) else symbol,
                "source": source_row.get("source") if isinstance(source_row, dict) else None,
                "source_url": source_row.get("source_url") if isinstance(source_row, dict) else None,
                "source_timestamp": (
                    candles[-1].get("close_time")
                    if isinstance(candles, list) and candles and isinstance(candles[-1], dict)
                    else None
                ),
                "received_at": source_row.get("received_at") if isinstance(source_row, dict) else None,
                "completion_time_reference": (
                    source_row.get("completion_time_reference") if isinstance(source_row, dict) else None
                ),
                "completion_time_timestamp": (
                    source_row.get("completion_time_timestamp") if isinstance(source_row, dict) else None
                ),
                "completed_candles_only": (
                    analysis.get("completed_candles_only") is True if isinstance(analysis, dict) else False
                ),
                "analysis": analysis,
                "error": source_row.get("error") if isinstance(source_row, dict) else "Timeframe observation missing.",
            })

        trade_observation = None
        trade_error = None
        if provider_halted.is_set():
            trade_error = {
                "exchange": "binance",
                "error": "Provider circuit breaker is open; final trade verification was skipped.",
                "upstream_status": provider_halt_details.get("status"),
                "retry_after": provider_halt_details.get("retry_after"),
            }
        else:
            try:
                trade_observation = binance_adapter.get_recent_trade(symbol, max_age_seconds=30)
            except ExchangeDataError as exc:
                if exc.status_code in (403, 418, 429, 451):
                    provider_halt_details.update({"status": exc.status_code, "reason": str(exc), "retry_after": exc.retry_after})
                    provider_halted.set()
                trade_error = {
                    "exchange": "binance",
                    "error": str(exc),
                    "upstream_status": exc.status_code,
                    "retry_after": exc.retry_after,
                }
        market_report = {
            "exchange": "binance",
            "fallback_used": False,
            "symbol": symbol,
            "market_observation": trade_observation,
            "market_observation_error": trade_error,
            "timeframes": final_timeframes,
        }
        final_report = build_market_signal_report(
            symbol, market_report, generated_at=datetime.now(timezone.utc).isoformat()
        )
        final_report["fresh_candle_refetch"] = True
        final_report["fresh_candle_refetch_complete"] = (
            len(final_timeframes) == 4
            and all(
                row.get("exchange") == "binance"
                and row.get("symbol") == symbol
                and row.get("completed_candles_only") is True
                and isinstance(row.get("analysis"), dict)
                and isinstance(row["analysis"].get("sample_size"), int)
                and row["analysis"]["sample_size"] >= 200
                and isinstance(row.get("received_at"), str)
                and isinstance(row.get("completion_time_timestamp"), str)
                for row in final_timeframes
            )
        )
        if trade_error is not None:
            final_report["market_observation_error"] = trade_error
        expected_direction = "BUY" if bias == "bullish" else "SELL"
        if final_report.get("signal") in ("BUY", "SELL") and final_report.get("signal") != expected_direction:
            final_report = dict(final_report)
            final_report["signal"] = "HOLD"
            final_report["signal_direction"] = None
            final_report["research_status"] = "no_opportunity"
            final_report["scenarios"] = {"bullish": None, "bearish": None}
            data_quality = dict(final_report.get("data_quality") or {})
            reasons = list(data_quality.get("reasons") or [])
            reasons.append("Final signal direction conflicts with the independent technical shortlist bias.")
            data_quality["reasons"] = reasons
            final_report["data_quality"] = data_quality
        candidate["final_verification"] = final_report

    directional_candidates = [
        candidate for candidate in final_candidates
        if (candidate.get("final_verification") or {}).get("signal") in ("BUY", "SELL")
    ]
    directional_sides = {
        candidate["final_verification"]["signal"] for candidate in directional_candidates
    }
    if len(directional_sides) == 1:
        selected_signal = next(iter(directional_sides))
        selected_candidate = max(
            directional_candidates,
            key=lambda candidate: (
                ((candidate.get("final_verification") or {}).get("evidence") or {})
                .get("bullish" if selected_signal == "BUY" else "bearish", {})
                .get("score", 0)
            ),
        )
        decision = {
            "signal": selected_signal,
            "symbol": selected_candidate.get("symbol"),
            "signal_count": len(directional_candidates),
            "reason": "The same conditional direction passed final same-venue candle and fresh-trade verification.",
            "conditional": True,
            "execution_enabled": False,
            "is_trading_signal": False,
            "signal_eligible": False,
        }
    elif len(directional_sides) > 1:
        decision = {
            "signal": "HOLD",
            "symbol": None,
            "signal_count": len(directional_candidates),
            "reason": "Top candidates produced conflicting conditional directions; no single decision is selected.",
            "conditional": False,
            "execution_enabled": False,
            "is_trading_signal": False,
            "signal_eligible": False,
        }
    else:
        decision = {
            "signal": "HOLD",
            "symbol": None,
            "signal_count": 0,
            "reason": "No candidate passed all final same-venue candle, trend, momentum, structure and fresh-trade checks.",
            "conditional": False,
            "execution_enabled": False,
            "is_trading_signal": False,
            "signal_eligible": False,
        }

    completed_at = datetime.now(timezone.utc).isoformat()
    coverage = build_scan_coverage(
        scan,
        deep=deep,
        decision=decision,
        requested_limit=universe_limit,
        min_quote_volume=min_quote_volume,
        min_market_cap_usd=min_market_cap_usd,
        completed_at=completed_at,
        job_id=saved_checkpoint.get("scan_id") if job_checkpoint is not None else None,
    )
    pair_total = pair_universe.get("eligible_pairs_discovered") if isinstance(pair_universe, dict) else None
    deep_accounting = deep.get("accounting", {}) if isinstance(deep.get("accounting"), dict) else {}
    pair_attempted = deep_accounting.get("deep_analyses_succeeded", 0) + deep_accounting.get("deep_analyses_failed", 0)
    pair_results = deep.get("results", []) if isinstance(deep.get("results"), list) else []
    complete_pair_candles = sum(
        1 for row in pair_results
        if isinstance(row, dict)
        and isinstance((row.get("technical_analysis") or {}).get("timeframes"), dict)
        and all(
            ((row.get("technical_analysis") or {}).get("timeframes") or {}).get(tf, {}).get("status") == "validated"
            for tf in ("15m", "1h", "4h", "1d")
        )
    )
    pair_scan_coverage = {
        "eligible_pairs_discovered": pair_total,
        "pairs_selected_for_candles": deep_accounting.get("selected_for_deep_analysis", 0),
        "pairs_attempted": pair_attempted,
        "pairs_with_complete_candles": complete_pair_candles,
        "pairs_without_complete_candles": max(0, pair_attempted - complete_pair_candles),
        "pairs_failed": deep_accounting.get("deep_analyses_failed", 0),
        "pairs_not_scanned": max(0, pair_total - pair_attempted) if isinstance(pair_total, int) else None,
        "attempted_pct": round(pair_attempted / pair_total * 100, 2) if isinstance(pair_total, int) and pair_total > 0 else None,
        "coverage_pct": round(complete_pair_candles / pair_total * 100, 2) if isinstance(pair_total, int) and pair_total > 0 else None,
        "status": "complete" if isinstance(pair_total, int) and pair_attempted == pair_total and complete_pair_candles == pair_total and deep_accounting.get("deep_analyses_failed", 0) == 0 else "partial",
        "provider_circuit_breaker": {
            "halted": provider_halted.is_set(),
            "upstream_status": provider_halt_details.get("status"),
            "reason": provider_halt_details.get("reason"),
            "retry_after": provider_halt_details.get("retry_after"),
        },
        "interpretation": "complete means every discovered eligible Binance Spot pair received validated 15m/1h/4h/1d candles; otherwise this scan is partial.",
    }

    return {
        "schema_version": "1.0",
        "report_type": "global_market_universe_analysis",
        "pair_scan_coverage": pair_scan_coverage,
        "coverage_contract": coverage,
        "status": deep.get("status"),
        "generated_at": deep.get("finished_at"),
        "source_scan": {
            "status": scan.get("status"),
            "asset_universe": scan.get("asset_universe"),
            "venue_snapshot": scan.get("venue_snapshot"),
            "counts": scan.get("counts"),
            "candidate_count": len(candidates),
            "quote_asset": scan.get("quote_asset"),
            "thresholds": scan.get("thresholds"),
        },
        "deep_analysis": deep,
        "decision": decision,
        "final_verification": {
            "candidate_limit": 3,
            "checked_candidates": final_checked_count,
            "signal_count": len(directional_candidates),
            "same_venue_recent_trade_required": True,
            "trade_max_age_seconds": 30,
            "execution_enabled": False,
        },
        "api_contract": {
            "endpoint": "/api/v1/research/universe/analyze",
            "access": "private_mode_only",
            "provider_access_default": "disabled",
            "max_deep_candidates": 10,
            "timeframes": ["15m", "1h", "4h", "1d"],
            "candles_requested_per_timeframe": 201,
            "completed_candles_required_per_timeframe": 200,
            "max_workers": 2,
            "persistent": False,
            "final_verification_candidates": 3,
            "fresh_same_venue_trade_required": True,
            "execution_enabled": False,
        },
    }






@app.post("/api/v1/research/universe/analyze", tags=["market universe"])
def analyze_market_universe(
    quote_asset: str = Query(default="USDT", min_length=2, max_length=10),
    min_quote_volume: float = Query(default=1_000_000, gt=0, le=1_000_000_000_000),
    min_market_cap_usd: float | None = Query(default=None, gt=0, le=1_000_000_000_000_000),
    max_deep_candidates: int = Query(default=1_000, ge=1, le=1_000),
    universe_limit: int = Query(default=10_000, ge=1, le=10_000),
) -> dict:
    """Run the synchronous research endpoint; durable jobs use the same core pipeline."""
    return _analyze_market_universe_impl(
        quote_asset=quote_asset,
        min_quote_volume=min_quote_volume,
        min_market_cap_usd=min_market_cap_usd,
        max_deep_candidates=max_deep_candidates,
        universe_limit=universe_limit,
    )

# Durable scanner jobs are private and disabled whenever provider access is
# disabled. SQLite is intentionally single-process/single-instance only.
_scan_job_store = None
_scan_job_worker = None
_scan_job_lock = threading.Lock()


def _run_durable_scan_job(payload, checkpoint, save_checkpoint):
    if payload.get("scanner_type") == "binance_usdm_futures":
        return run_usdm_futures_scan_job(
            payload,
            checkpoint,
            save_checkpoint,
            adapter=binance_futures_research_adapter,
        )
    return _analyze_market_universe_impl(
        quote_asset=payload["quote_asset"],
        min_quote_volume=payload["min_quote_volume"],
        min_market_cap_usd=payload.get("min_market_cap_usd"),
        max_deep_candidates=payload["max_deep_candidates"],
        universe_limit=payload["universe_limit"],
        job_checkpoint=checkpoint,
        checkpoint_callback=save_checkpoint,
    )


def _ensure_scan_job_worker():
    global _scan_job_store, _scan_job_worker
    with _scan_job_lock:
        if _scan_job_store is None:
            _scan_job_store = create_scan_job_store()
        binance_futures_research_adapter.configure_cooldown_store(_scan_job_store)
        binance_adapter.configure_cooldown_store(_scan_job_store)
        if _scan_job_worker is None:
            _scan_job_worker = ScanJobWorker(
                _scan_job_store,
                _run_durable_scan_job,
            )
        _scan_job_worker.start()
        return _scan_job_store, _scan_job_worker


@app.on_event("startup")
def start_durable_scan_worker():
    """Recover stale single-instance jobs and start the local worker."""
    _ensure_scan_job_worker()


@app.on_event("shutdown")
def stop_durable_scan_worker():
    if _scan_job_worker is not None:
        _scan_job_worker.stop()


@app.get("/api/v1/scanner/cooldown", tags=["market universe"])
def get_scanner_provider_cooldown(response: Response):
    """Expose the saved Spot provider cooldown so the UI can hide the start action."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    store, _ = _ensure_scan_job_worker()
    try:
        cooldown = store.get_provider_cooldown("binance")
    except Exception as exc:
        raise HTTPException(status_code=503, detail={
            "status": "provider_cooldown_state_unavailable",
            "message": "The saved Binance cooldown could not be checked.",
        }) from exc
    cooldown_durable = (
        os.getenv("SCAN_JOB_STORAGE", "sqlite").strip().lower() == "postgres"
        or os.getenv("SCANNER_COOLDOWN_DURABILITY_CONFIRMED", "false").strip().lower() == "true"
    )
    if not cooldown:
        return {
            "active": False,
            "retry_after_seconds": 0,
            "provider": "binance_spot",
            "cooldown_durable": cooldown_durable,
        }
    remaining = max(0, (int(cooldown["cooldown_until_ms"]) - int(time.time() * 1000) + 999) // 1000)
    return {
        "active": remaining > 0,
        "retry_after_seconds": remaining,
        "upstream_status": cooldown.get("status_code"),
        "provider": "binance_spot",
        "cooldown_durable": cooldown_durable,
    }


@app.post("/api/v1/scanner/scan", tags=["market universe"], status_code=202)
def create_scanner_job(
    request: Request,
    response: Response,
    quote_asset: str = Query(default="USDT", min_length=2, max_length=10),
    min_quote_volume: float = Query(default=1_000_000, gt=0, le=1_000_000_000_000),
    min_market_cap_usd: float | None = Query(default=None, gt=0, le=1_000_000_000_000_000),
    max_deep_candidates: int = Query(default=1_000, ge=1, le=1_000),
    universe_limit: int = Query(default=10_000, ge=1, le=10_000),
):
    """Queue one durable, private market-research scan; never submits orders."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    if not BINANCE_DATA_ACCESS_ENABLED or not UNIVERSE_SCAN_BINANCE_ENABLED:
        raise HTTPException(status_code=503, detail={
            "status": "provider_access_disabled",
            "message": "Scanner provider access is disabled pending owner permission review.",
            "live_scan_performed": False,
        })
    request_key = request.headers.get("Idempotency-Key")
    if request_key is not None:
        request_key = request_key.strip()
        if not request_key or len(request_key) > 128 or not re.fullmatch(r"[A-Za-z0-9._:-]+", request_key):
            raise HTTPException(status_code=422, detail="Idempotency-Key must be 1-128 safe ASCII characters.")
    payload = {
        "quote_asset": quote_asset.upper(),
        "min_quote_volume": min_quote_volume,
        "min_market_cap_usd": min_market_cap_usd,
        "max_deep_candidates": max_deep_candidates,
        "universe_limit": universe_limit,
    }
    store, worker = _ensure_scan_job_worker()
    try:
        cooldown = store.get_provider_cooldown("binance")
    except Exception as exc:
        raise HTTPException(status_code=503, detail={
            "status": "provider_cooldown_state_unavailable",
            "provider": "binance_spot",
            "message": "Binance cooldown state could not be checked. Scanner startup is paused to avoid violating an exchange restriction.",
            "live_scan_performed": False,
        }) from exc
    if cooldown:
        try:
            cooldown_until_ms = int(cooldown["cooldown_until_ms"])
            remaining_seconds = max(
                1,
                (cooldown_until_ms - int(time.time() * 1000) + 999) // 1000,
            )
        except (KeyError, TypeError, ValueError):
            raise HTTPException(status_code=503, detail={
                "status": "provider_cooldown_state_invalid",
                "provider": "binance_spot",
                "message": "The saved Binance cooldown state is invalid. Scanner startup is paused.",
                "live_scan_performed": False,
            })
        raise HTTPException(
            status_code=429,
            detail={
                "status": "provider_cooldown_active",
                "provider": "binance_spot",
                "message": "Binance Spot is temporarily restricted. No scan was queued or started.",
                "upstream_status": cooldown.get("status_code"),
                "retry_after_seconds": remaining_seconds,
                "live_scan_performed": False,
            },
            headers={"Retry-After": str(remaining_seconds)},
        )
    try:
        job, created = store.create_or_get(
            payload, request_key=_namespaced_scanner_request_key("spot", request_key)
        )
    except ActiveScanExists as exc:
        raise HTTPException(status_code=409, detail={
            "error": "A scan is already queued or running.",
            "active_scan": exc.active_job,
        }) from exc
    if created:
        worker.notify()
    return JSONResponse(
        content={**job, "created": created, "status_url": f"/api/v1/scanner/scans/{job['scan_id']}"},
        status_code=202,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )





def _require_scanner_post_csrf(request: Request) -> None:
    """Require a non-simple owner action header and an allowlisted browser Origin."""
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HTTPException(status_code=403, detail="A same-origin scanner action header is required.")
    origin = request.headers.get("Origin")
    if origin and origin.rstrip("/") not in ALLOWED_CORS_ORIGINS:
        raise HTTPException(status_code=403, detail="Cross-origin scanner requests are not allowed.")
    if request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
        raise HTTPException(status_code=403, detail="Cross-site scanner requests are not allowed.")


@app.post("/api/v1/scanner/futures/scan", tags=["market universe"], status_code=202)
def create_usdm_futures_scanner_job(
    request: Request,
    response: Response,
    max_pairs: int = Query(default=50, ge=1, le=100),
    candle_limit: int = Query(default=100, ge=35, le=100),
    request_weight_budget: int | None = Query(default=None, ge=44, le=1_000),
    benchmark_symbol: str = Query(default="BTCUSDT", min_length=6, max_length=20),
):
    """Queue an owner-only USD-M Futures scan; data-use clearance is mandatory."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    _require_scanner_owner_route(status_code=404)
    if not BINANCE_USDM_FUTURES_SCAN_ENABLED or not BINANCE_USDM_FUTURES_DATA_USE_CLEARED:
        raise HTTPException(status_code=503, detail={
            "status": "provider_access_disabled",
            "message": (
                "USD-M Futures scanning is disabled. Enable only in private owner mode "
                "after written data-use/hosting clearance."
            ),
            "live_scan_performed": False,
        })
    _require_scanner_post_csrf(request)
    normalized_benchmark = benchmark_symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,12}USDT", normalized_benchmark):
        raise HTTPException(status_code=422, detail="benchmark_symbol must be a valid USDT perpetual symbol.")
    effective_request_weight_budget = (
        request_weight_budget
        if request_weight_budget is not None
        else min(1_000, max(44, 42 + (6 * max_pairs)))
    )
    request_key = request.headers.get("Idempotency-Key")
    if request_key is not None:
        request_key = request_key.strip()
        if not request_key or len(request_key) > 128 or not re.fullmatch(r"[A-Za-z0-9._:-]+", request_key):
            raise HTTPException(status_code=422, detail="Idempotency-Key must be 1-128 safe ASCII characters.")
    payload = {
        "scanner_type": "binance_usdm_futures",
        "max_pairs": max_pairs,
        "candle_limit": candle_limit,
        "request_weight_budget": effective_request_weight_budget,
        "benchmark_symbol": normalized_benchmark,
    }
    store, worker = _ensure_scan_job_worker()
    try:
        job, created = store.create_or_get(
            payload, request_key=_namespaced_scanner_request_key("binance_usdm_futures", request_key)
        )
    except ActiveScanExists as exc:
        raise HTTPException(status_code=409, detail={
            "error": "A scan is already queued or running.",
            "active_scan": exc.active_job,
        }) from exc
    if created:
        worker.notify()
    return JSONResponse(
        content={**job, "created": created, "status_url": f"/api/v1/scanner/scans/{job['scan_id']}"},
        status_code=202,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )

def _require_scanner_job_result_clearance(job: dict) -> None:
    """Apply the clearance for the actual scanner venue, not every venue."""
    scanner_type = str(job.get("scanner_type") or "spot").strip().lower()
    if scanner_type in {"spot", "binance_spot"}:
        provider = "binance"
    elif scanner_type == "binance_usdm_futures":
        provider = "binance_futures"
    else:
        raise HTTPException(status_code=503, detail={
            "status": "scanner_type_unsupported",
            "message": "The saved scanner job has an unsupported scanner type; results are withheld.",
            "upstream_request_made": False,
        })
    if not is_provider_cleared(provider):
        raise HTTPException(status_code=451, detail={
            "status": "blocked_by_policy",
            "data_status": "blocked_by_policy",
            "providers": [provider],
            "upstream_request_made": False,
            "message": f"{provider} data-use clearance is not enabled.",
        })


@app.get("/api/v1/scanner/latest", tags=["market universe"])
def get_latest_scanner_job(response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    store, _ = _ensure_scan_job_worker()
    job = store.latest()
    if job:
        _require_scanner_job_result_clearance(job)
        if job.get("scanner_type") == "binance_usdm_futures" and not _futures_job_results_enabled():
            raise HTTPException(status_code=404, detail="Not found.")
    return job or {"state": "not_started", "scan_id": None}


@app.get("/api/v1/scanner/scans/{scan_id}", tags=["market universe"])
def get_scanner_job(scan_id: str, response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", scan_id):
        raise HTTPException(status_code=422, detail="Invalid scan ID.")
    store, _ = _ensure_scan_job_worker()
    job = store.get(scan_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Scan job not found.")
    if job.get("scanner_type") == "binance_usdm_futures" and not _futures_job_results_enabled():
        raise HTTPException(status_code=404, detail="Not found.")
    return job



@app.get("/api/v1/scanner/backtest/{symbol}", tags=["market universe"])
def get_scanner_backtest(
    symbol: str,
    interval: str = Query(default="1h", pattern="^(15m|1h|4h|1d)$"),
    limit: int = Query(default=500, ge=250, le=500),
):
    """Run a bounded long-only walk-forward baseline using Binance Spot history."""
    _require_scanner_owner_route(status_code=404)
    if not BINANCE_DATA_ACCESS_ENABLED or not UNIVERSE_SCAN_BINANCE_ENABLED:
        raise HTTPException(status_code=503, detail="Binance backtesting is disabled until provider-use permission is resolved.")
    normalized_symbol = str(symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,30}USDT", normalized_symbol):
        raise HTTPException(status_code=422, detail="symbol must be a Binance Spot USDT pair.")
    try:
        server_time_ms = binance_adapter.get_server_time_ms(force_refresh=True)
        symbol_payload = binance_adapter.get_klines(normalized_symbol, interval, limit=limit, server_time_ms=server_time_ms)
        benchmark_payload = binance_adapter.get_klines("BTCUSDT", interval, limit=limit, server_time_ms=server_time_ms)
        report = run_walk_forward_backtest(
            symbol_payload.get("candles", []),
            benchmark_payload.get("candles", []),
            symbol=normalized_symbol,
            interval=interval,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        status = exc.status_code if exc.status_code in (403, 418, 429, 451) else 503
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        raise HTTPException(status_code=status, detail={
            "status": "backtest_market_data_unavailable",
            "provider": "binance_spot",
            "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after,
        }, headers=headers) from exc
    report["source"] = {
        "exchange": "binance_spot",
        "symbol": normalized_symbol,
        "benchmark_symbol": "BTCUSDT",
        "interval": interval,
        "symbol_received_at": symbol_payload.get("received_at"),
        "benchmark_received_at": benchmark_payload.get("received_at"),
        "server_time_ms": server_time_ms,
    }
    return JSONResponse(content=report, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})

@app.get("/api/v1/scanner/scans/{scan_id}/result", tags=["market universe"])
def get_scanner_job_result(scan_id: str):
    """Return the completed research report to the authenticated private owner."""
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", scan_id):
        raise HTTPException(status_code=422, detail="Invalid scan ID.")
    store, _ = _ensure_scan_job_worker()
    job = store.get(scan_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Scan job not found.")
    _require_scanner_job_result_clearance(job)
    if job.get("scanner_type") == "binance_usdm_futures" and not _futures_job_results_enabled():
        raise HTTPException(status_code=404, detail="Not found.")
    result = store.get_result(scan_id)
    if result is None:
        raise HTTPException(status_code=409, detail={
            "state": job["state"],
            "message": "The scan report is available only after the job completes.",
        })
    return JSONResponse(content=result, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})

@app.post("/api/v1/scanner/scans/{scan_id}/backtest/{symbol}", tags=["AI research"])
def backtest_futures_scan_result(
    scan_id: str,
    symbol: str,
    response: Response,
    initial_equity: float = Query(default=10_000.0, gt=0, le=1_000_000_000),
    fee_bps_per_side: float = Query(default=6.0, ge=0, le=1_000),
    slippage_bps_per_side: float = Query(default=5.0, ge=0, le=1_000),
    risk_per_trade: float = Query(default=0.01, gt=0, le=0.05),
    max_leverage: float = Query(default=1.0, ge=1, le=2),
    folds: int = Query(default=3, ge=2, le=5),
):
    """Run research-only point-in-time backtesting on candles from a completed private Futures scan."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    _require_scanner_owner_route(status_code=404)
    if not _futures_job_results_enabled():
        raise HTTPException(status_code=404, detail="Not found.")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", scan_id):
        raise HTTPException(status_code=422, detail="Invalid scan ID.")
    normalized_symbol = str(symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized_symbol):
        raise HTTPException(status_code=422, detail="Invalid USD-M Futures symbol.")

    store, _ = _ensure_scan_job_worker()
    job = store.get(scan_id)
    if job is None or job.get("scanner_type") != "binance_usdm_futures":
        raise HTTPException(status_code=404, detail="Futures scan job not found.")
    if job.get("state") != "completed":
        raise HTTPException(status_code=409, detail={
            "state": job.get("state"),
            "message": "Backtesting is available only after the Futures scan completes.",
        })
    report = store.get_result(scan_id)
    if not isinstance(report, dict) or report.get("scanner_type") != "binance_usdm_futures":
        raise HTTPException(status_code=409, detail="Completed Futures scan report is unavailable.")
    scan = report.get("scan") if isinstance(report.get("scan"), dict) else {}
    rows = scan.get("results") if isinstance(scan.get("results"), list) else []
    by_symbol = {
        str(row.get("symbol", "")).upper(): row
        for row in rows
        if isinstance(row, dict) and isinstance(row.get("symbol"), str)
    }
    signals = report.get("signals") if isinstance(report.get("signals"), dict) else {}
    benchmark = signals.get("benchmark") if isinstance(signals.get("benchmark"), dict) else {}
    benchmark_symbol = str(benchmark.get("symbol", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,20}", benchmark_symbol):
        raise HTTPException(status_code=409, detail="The scan report has no valid benchmark identity.")
    asset_row = by_symbol.get(normalized_symbol)
    benchmark_row = by_symbol.get(benchmark_symbol)
    if asset_row is None or benchmark_row is None:
        raise HTTPException(status_code=404, detail="Requested asset or benchmark candles are absent from this scan.")

    def candle_map(row):
        sections = row.get("candles") if isinstance(row.get("candles"), dict) else {}
        return {
            interval: (
                section.get("data")
                if isinstance(section, dict) and isinstance(section.get("data"), list)
                else None
            )
            for interval in ("15m", "1h", "4h")
            for section in [sections.get(interval)]
        }

    try:
        result = run_usdm_futures_backtest(
            normalized_symbol,
            candle_map(asset_row),
            candle_map(benchmark_row),
            benchmark_symbol=benchmark_symbol,
            initial_equity=initial_equity,
            fee_bps_per_side=fee_bps_per_side,
            slippage_bps_per_side=slippage_bps_per_side,
            risk_per_trade=risk_per_trade,
            max_leverage=max_leverage,
            folds=folds,
            funding_events=None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return JSONResponse(
        content={
            **result,
            "backtest_context": {
                "scan_id": scan_id,
                "scan_generated_at": report.get("generated_at"),
                "benchmark_symbol": benchmark_symbol,
                "funding_events_included": False,
                "live_verified": False,
                "research_only": True,
                "orders_created": False,
            },
        },
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )
