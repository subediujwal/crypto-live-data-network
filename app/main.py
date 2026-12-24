"""Versioned API and responsive web application."""
from datetime import datetime, timezone
from pathlib import Path
import os
import re
import threading
import time

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.analysis.indicators import analyze_candles
from app.analysis.analyst import build_analyst_report
from app.analysis.scanners import SUPPORTED_SCAN_TIMEFRAMES, build_breakout_item, build_volatility_item, rank_volatility_items
from app.storage.signals import SignalStore
from app.storage.github_archive import GitHubSignalArchive, SignalArchiveError, SignalArchiveNotConfigured
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.binance_futures import BinanceUsdMFuturesAdapter
from app.exchanges.coinbase import CoinbaseAdapter
from app.exchanges.bybit import BybitAdapter
from app.exchanges.kraken import KrakenAdapter
from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError

app = FastAPI(
    title="Crypto Live Data Network API",
    description="Source-aware cryptocurrency market data, technical analysis, and AI-friendly JSON APIs. Venue identity and timestamp semantics are preserved.",
    version="0.5.0",
)
binance_adapter = BinanceSpotAdapter()
binance_futures_adapter = BinanceUsdMFuturesAdapter()
coinbase_adapter = CoinbaseAdapter()
bybit_adapter = BybitAdapter()
kraken_adapter = KrakenAdapter()
coingecko_adapter = CoinGeckoAdapter()
WEB_DIR = Path(__file__).parent / "web"
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

_ANALYST_CACHE: dict[str, tuple[float, dict]] = {}
_ANALYST_CACHE_LOCK = threading.Lock()
_SCANNER_CACHE: dict[str, tuple[float, dict]] = {}

def _cached_analyst_report_is_fresh(report: dict, *, now: datetime | None = None) -> bool:
    """Do not reuse a cached verified trade after its source-event freshness expires."""
    current = report.get("current_market") or {}
    if current.get("live_verified") is not True:
        return True
    timestamp = current.get("source_timestamp")
    if not isinstance(timestamp, str) or not timestamp:
        return False
    try:
        event_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    if event_time.tzinfo is None or event_time.utcoffset() is None:
        return False
    reference_time = now or datetime.now(timezone.utc)
    age_seconds = (reference_time - event_time).total_seconds()
    return -5 <= age_seconds <= 30


SIGNAL_DB_PATH = os.getenv("SIGNAL_DB_PATH", "/tmp/crypto-live-data-network-signals.sqlite3")
signal_store = SignalStore(SIGNAL_DB_PATH)


def _signal_archive() -> GitHubSignalArchive:
    return GitHubSignalArchive(
        os.getenv("GITHUB_ARCHIVE_TOKEN"),
        os.getenv("GITHUB_ARCHIVE_REPOSITORY", "subediujwal/crypto-live-data-network"),
        os.getenv("GITHUB_ARCHIVE_BRANCH", "signals/archive"),
    )


@app.get("/", include_in_schema=False)
def dashboard():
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


@app.get("/api/v1/data-quality", tags=["data"])
def data_quality() -> dict:
    return {
        "status": "configured_not_checked", "live_verified": False, "sources_configured": 5,
        "sources": [
            {"exchange": "binance", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["ticker_price", "recent_trade", "rolling_24h_statistics", "ohlcv_klines"],
             "limitations": ["Ticker endpoint has no source event timestamp; use recent_trade for event-time freshness.", "Recent trade is live_verified only when event age is within the requested threshold.", "Kline timestamps are candle boundaries, not latest-trade timestamps."]},
            {"exchange": "coinbase", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["recent_trade", "ohlcv_candles"],
             "limitations": ["Recent trade is live_verified only when event age is within the requested threshold.", "Candle start is a bucket boundary, not a latest-trade timestamp.", "Public candle endpoint is window-limited to 350 records."]},
            {"provider": "coingecko", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["global_asset_catalogue", "aggregated_usd_prices"],
             "limitations": ["Requires a free CoinGecko Demo API key.", "Catalogue assets are not necessarily active tradable markets.", "Aggregated prices are not exchange-specific trades."]},
            {"exchange": "bybit", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "linear_derivatives_tickers", "inverse_derivatives_tickers"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Only markets listed on Bybit are available."]},
            {"exchange": "kraken", "status": "configured_not_checked", "live_verified": False,
             "available_data": ["spot_tickers", "best_bid_ask", "24h_volume"],
             "limitations": ["Ticker snapshots do not include a latest-trade event timestamp; live_verified remains false.", "Kraken uses venue-native pair identifiers such as XBTUSD."]},
        ],
        "message": "Four exchange adapters and one global asset-data provider are configured. This endpoint does not probe upstream connectivity.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/market/rankings", tags=["market data"])
def get_market_rankings() -> dict:
    """Return cached volume leaders and 24h movers from the top-100 market-cap universe."""
    try:
        return coingecko_adapter.get_market_rankings()
    except CoinGeckoDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        raise HTTPException(status_code=status, detail={
            "source": "coingecko", "error": str(exc),
            "upstream_status": exc.status_code, "data_status": "unavailable",
            "setup": "Set COINGECKO_DEMO_API_KEY in Render Environment to enable CoinGecko market rankings.",
        }) from exc


@app.get("/api/v1/market/global", tags=["market data"])
def get_global_market_snapshot() -> dict:
    """Return cached aggregated global market capitalization, volume and dominance."""
    try:
        return coingecko_adapter.get_global_market()
    except CoinGeckoDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        raise HTTPException(status_code=status, detail={
            "source": "coingecko", "error": str(exc),
            "upstream_status": exc.status_code, "data_status": "unavailable",
            "setup": "Set COINGECKO_DEMO_API_KEY in Render Environment to enable CoinGecko global market data.",
        }) from exc


@app.get("/api/v1/coins", tags=["global asset directory"])
def get_global_coin_directory(
    search: str = Query(default="", max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    ids: str | None = Query(default=None, max_length=5000),
) -> dict:
    """Search/paginate the asset catalogue or fetch a bounded ID set for a local watchlist."""
    if ids is not None and search.strip():
        raise HTTPException(status_code=422, detail="ids cannot be combined with search.")
    try:
        requested_ids = None
        if ids is not None:
            requested_ids = [item.strip() for item in ids.split(",") if item.strip()]
            if not 1 <= len(requested_ids) <= 50:
                raise ValueError("ids must contain between 1 and 50 comma-separated CoinGecko IDs.")
        return coingecko_adapter.get_directory(search=search, page=page, limit=limit, ids=requested_ids)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except CoinGeckoDataError as exc:
        status = 429 if exc.status_code == 429 else 503
        raise HTTPException(status_code=status, detail={
            "source": "coingecko", "error": str(exc),
            "upstream_status": exc.status_code, "data_status": "unavailable",
            "setup": "Create a free CoinGecko Demo API key and set COINGECKO_DEMO_API_KEY in Render Environment. Do not put the key in frontend code or GitHub.",
        }) from exc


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
def get_candles(
    symbol: str,
    interval: str = Query(default="1m"),
    limit: int = Query(default=100, ge=1, le=500),
    start_time_ms: int | None = Query(default=None, ge=0),
    end_time_ms: int | None = Query(default=None, ge=0),
) -> dict:
    try:
        window = {}
        if start_time_ms is not None:
            window["start_time_ms"] = start_time_ms
        if end_time_ms is not None:
            window["end_time_ms"] = end_time_ms
        return binance_adapter.get_klines(symbol, interval, limit, **window)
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






def _run_market_scanner(scanner: str, timeframe: str, limit: int) -> dict:
    if timeframe not in SUPPORTED_SCAN_TIMEFRAMES:
        raise HTTPException(status_code=422, detail="timeframe must be one of 1h, 4h or 1d")
    cache_key = f"{scanner}:{timeframe}:{limit}"
    with _ANALYST_CACHE_LOCK:
        cached = _SCANNER_CACHE.get(cache_key)
        if cached and time.monotonic() - cached[0] < 60:
            return {**cached[1], "cache_status": "cached", "cache_age_seconds": round(time.monotonic() - cached[0], 3)}
    try:
        universe = binance_adapter.get_top_usdt_symbols(limit=limit)
    except (ExchangeDataError, ValueError) as exc:
        raise HTTPException(status_code=503, detail={"data_status": "universe_unavailable", "error": str(exc)}) from exc
    results, errors = [], []
    for symbol in universe["symbols"]:
        try:
            market = binance_adapter.get_klines(symbol, timeframe, 250)
            item = (
                build_volatility_item(symbol, market, timeframe)
                if scanner == "volatility"
                else build_breakout_item(symbol, market, timeframe)
            )
            results.append(item)
        except (ExchangeDataError, ValueError) as exc:
            errors.append({"symbol": symbol, "data_status": "unavailable", "error": str(exc)})
    if scanner == "volatility":
        results = rank_volatility_items(results)
    else:
        priority = {
            "confirmed_bullish_breakout": 0, "confirmed_bearish_breakout": 0,
            "unconfirmed_bullish_breakout": 1, "unconfirmed_bearish_breakout": 1,
            "no_breakout": 2,
        }
        results.sort(key=lambda item: (
            priority.get(item["status"], 3),
            -(item.get("breakout_volume_ratio_20") or 0),
        ))
    report = {
        "schema_version": "1.0",
        "scanner": scanner,
        "exchange": "binance",
        "timeframe": timeframe,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "universe": universe,
        "symbols_requested": len(universe["symbols"]),
        "symbols_scanned": len(results),
        "results": results,
        "errors": errors,
        "data_quality": {
            "status": "complete" if not errors and results else "partial" if results else "unavailable",
            "successful_symbols": len(results),
            "failed_symbols": len(errors),
            "historical_candles_only": True,
            "incomplete_candles_excluded": True,
        },
        "is_trading_signal": False,
        "execution_enabled": False,
        "cache_status": "fresh",
        "cache_age_seconds": 0.0,
    }
    with _ANALYST_CACHE_LOCK:
        _SCANNER_CACHE[cache_key] = (time.monotonic(), report)
    return report



@app.get("/api/v1/stablecoins/monitor", tags=["stablecoin market data"])
def get_stablecoin_market_monitor() -> dict:
    """Return Binance Spot stablecoin/USDT observations, not global supply or USD-oracle data."""
    try:
        return binance_adapter.get_stablecoin_monitor()
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc

@app.get("/api/v1/scanners/volatility", tags=["market scanners"])
def get_volatility_scanner(
    timeframe: str = Query(default="1h"),
    limit: int = Query(default=10, ge=5, le=20),
) -> dict:
    return _run_market_scanner("volatility", timeframe, limit)


@app.get("/api/v1/scanners/breakouts", tags=["market scanners"])
def get_breakout_scanner(
    timeframe: str = Query(default="4h"),
    limit: int = Query(default=10, ge=5, le=20),
) -> dict:
    return _run_market_scanner("breakouts", timeframe, limit)

@app.get("/api/v1/futures/{symbol}", tags=["futures market data"])
def get_futures_market_data(symbol: str) -> dict:
    """Return independently sourced Binance USD-M mark, funding, OI and basis data."""
    normalized = symbol.strip().upper()
    try:
        mark_price = binance_futures_adapter.get_mark_price(normalized)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        mark_price = {"data_status": "unavailable", "live_verified": False, "error": str(exc)}

    def fetch_metric(function):
        try:
            return function(normalized)
        except (ExchangeDataError, ValueError) as exc:
            return {"data_status": "unavailable", "error": str(exc), "live_verified": False}

    funding = fetch_metric(lambda pair: binance_futures_adapter.get_funding_history(pair, limit=20))
    open_interest = fetch_metric(binance_futures_adapter.get_open_interest)
    open_interest_history = fetch_metric(
        lambda pair: binance_futures_adapter.get_open_interest_history(pair, period="1h", limit=30)
    )
    basis = fetch_metric(
        lambda pair: binance_futures_adapter.get_basis_history(pair, period="5m", limit=30)
    )
    current_verified = bool(mark_price.get("live_verified")) and bool(open_interest.get("live_verified"))
    successful = sum(
        item.get("data_status") not in ("unavailable", "empty_funding_history", "empty_open_interest_history", "empty_basis_history")
        for item in (mark_price, funding, open_interest, open_interest_history, basis)
    )
    return {
        "schema_version": "1.0",
        "symbol": normalized,
        "venue": "Binance USDⓈ-M Futures",
        "contract_scope": "USDT-margined perpetual market-data endpoints",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mark_price": mark_price,
        "funding_history": funding,
        "open_interest": open_interest,
        "open_interest_history": open_interest_history,
        "basis_history": basis,
        "data_quality": {
            "status": "verified" if current_verified else "partial" if successful else "degraded",
            "successful_components": successful,
            "required_components": 5,
            "current_mark_and_open_interest_verified": current_verified,
            "source_identity_preserved": True,
        },
        "limitations": [
            "Open-interest history is available only for the latest 30 days; periods with no trades may be omitted.",
            "USDⓈ-M top-trader long/short ratio endpoints require an API key and are intentionally excluded.",
            "The legacy all-market liquidation REST history endpoint is discontinued; account-specific force-order endpoints are not used. No complete liquidation history is claimed.",
            "This endpoint is read-only market data and has no order or trading capability.",
        ],
        "is_trading_signal": False,
        "execution_enabled": False,
    }

@app.get("/api/v1/signals/health", tags=["four-hour research signals"])
def get_signal_archive_health() -> dict:
    client = _signal_archive()
    archive = client.health()
    if archive["archive_configured"]:
        try:
            recent = client.list_runs(days=1, limit=1)
            archive["reachable"] = True
            archive["recent_run_count"] = recent["run_count"]
        except SignalArchiveError as exc:
            archive["reachable"] = False
            archive["error"] = str(exc)
    else:
        archive["reachable"] = False
    return {
        "schema_version": "1.0",
        "status": "available" if archive.get("reachable") else "degraded",
        "archive": archive,
        "local_fallback": signal_store.health(),
        "generation_schedule": "GitHub Actions schedule is guarded by the SIGNALS_SCHEDULE_ENABLED repository variable.",
    }


@app.get("/api/v1/signals/history", tags=["four-hour research signals"])
def get_signal_history(
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=30, ge=1, le=365),
    symbol: str | None = Query(default=None, min_length=3, max_length=20),
    status: str | None = Query(default=None),
) -> dict:
    try:
        result = _signal_archive().list_runs(days=days, limit=limit)
        signals = result["signals"]
        if symbol:
            signals = [signal for signal in signals if signal.get("symbol") == symbol.upper()]
        if status:
            signals = [signal for signal in signals if signal.get("status") == status]
        return {**result, "signals": signals, "signal_count": len(signals)}
    except SignalArchiveNotConfigured:
        return {
            "schema_version": "1.0", "data_status": "archive_not_configured",
            "storage_mode": "ephemeral_local_fallback", "durable": False,
            "signals": signal_store.list_signals(symbol=symbol, status=status, limit=min(limit, 500)),
            "warning": "Configure a read-only GITHUB_ARCHIVE_TOKEN in Render to read the durable private GitHub archive branch.",
        }
    except SignalArchiveError as exc:
        raise HTTPException(status_code=503, detail={"data_status": "archive_unavailable", "error": str(exc)}) from exc


@app.get("/api/v1/signals/performance", tags=["four-hour research signals"])
def get_signal_performance() -> dict:
    try:
        return _signal_archive().performance()
    except SignalArchiveNotConfigured:
        return {
            **signal_store.performance_summary(),
            "data_status": "archive_not_configured",
            "warning": "Performance shown here is only the local SQLite fallback; configure GITHUB_ARCHIVE_TOKEN for durable archive statistics.",
        }
    except SignalArchiveError as exc:
        raise HTTPException(status_code=503, detail={"data_status": "archive_unavailable", "error": str(exc)}) from exc


@app.get("/api/v1/signals/runs", tags=["four-hour research signals"])
def get_signal_runs(
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=30, ge=1, le=365),
) -> dict:
    try:
        result = _signal_archive().list_runs(days=days, limit=limit)
        return {key: result[key] for key in ("data_status", "storage_mode", "durable", "repository", "branch", "days", "runs", "run_count")}
    except SignalArchiveNotConfigured:
        return {
            "data_status": "archive_not_configured",
            "storage_mode": "ephemeral_local_fallback",
            "durable": False,
            "runs": signal_store.list_scan_runs(limit=limit),
        }
    except SignalArchiveError as exc:
        raise HTTPException(status_code=503, detail={"data_status": "archive_unavailable", "error": str(exc)}) from exc

@app.get("/api/v1/analyst/{symbol}", tags=["AI analyst"])
def get_ai_analyst_report(symbol: str) -> dict:
    """Build a cached, deterministic research snapshot for ChatGPT/Claude consumers."""
    normalized = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized):
        raise HTTPException(status_code=422, detail="Use a valid venue pair such as BTCUSDT.")

    with _ANALYST_CACHE_LOCK:
        cached = _ANALYST_CACHE.get(normalized)
        if cached and time.monotonic() - cached[0] < 30 and _cached_analyst_report_is_fresh(cached[1]):
            return {**cached[1], "cache_status": "cached", "cache_age_seconds": round(time.monotonic() - cached[0], 3)}

    timeframe_rows = []
    for interval in ("15m", "1h", "4h", "6h", "1d"):
        try:
            market = binance_adapter.get_klines(normalized, interval, 250)
            analysis = analyze_candles(market["candles"])
            timeframe_rows.append({
                "timeframe": interval, "exchange": market["exchange"],
                "source": market["source"], "source_url": market["source_url"],
                "received_at": market["received_at"], "candle_count": len(market["candles"]),
                "analysis_candle_count": analysis["sample_size"],
                "data_status": market["data_status"], "live_verified": False,
                "analysis": analysis,
            })
        except (ExchangeDataError, ValueError) as exc:
            timeframe_rows.append({
                "timeframe": interval, "exchange": "binance",
                "data_status": "unavailable", "live_verified": False,
                "error": str(exc),
                "upstream_status": getattr(exc, "status_code", None),
            })

    observations = []

    def record_observation(exchange, venue_symbol, quote_currency, fetch):
        try:
            data = fetch()
            price = data.get("price", data.get("last_price"))
            observations.append({
                "exchange": exchange, "symbol": venue_symbol,
                "quote_currency": quote_currency, "price": price,
                "data_status": data.get("data_status", "unavailable"),
                "live_verified": data.get("live_verified") is True,
                "source_timestamp": data.get("source_timestamp"),
                "received_at": data.get("received_at"),
                "source": data.get("source"), "source_url": data.get("source_url"),
            })
        except (ExchangeDataError, ValueError) as exc:
            observations.append({
                "exchange": exchange, "symbol": venue_symbol,
                "quote_currency": quote_currency, "price": None,
                "data_status": "unavailable", "live_verified": False,
                "source_timestamp": None, "received_at": None,
                "error": str(exc), "upstream_status": getattr(exc, "status_code", None),
            })

    quote = "USDT" if normalized.endswith("USDT") else "USD" if normalized.endswith("USD") else None
    record_observation("binance", normalized, quote, lambda: binance_adapter.get_recent_trade(normalized))
    if quote:
        base = normalized[:-4] if quote == "USDT" else normalized[:-3]
        coinbase_base = "BTC" if base == "XBT" else base
        record_observation("coinbase", f"{coinbase_base}-USD", "USD",
                           lambda: coinbase_adapter.get_recent_trade(f"{coinbase_base}-USD"))
        record_observation("bybit", normalized, quote, lambda: bybit_adapter.get_ticker(normalized))
        kraken_base = "XBT" if base == "BTC" else base
        kraken_pair = f"{kraken_base}USD"
        record_observation("kraken", kraken_pair, "USD", lambda: kraken_adapter.get_ticker(kraken_pair))
    else:
        for exchange in ("coinbase", "bybit", "kraken"):
            observations.append({
                "exchange": exchange, "symbol": normalized, "quote_currency": None,
                "price": None, "data_status": "unsupported_quote_for_cross_venue_comparison",
                "live_verified": False, "source_timestamp": None, "received_at": None,
            })

    report = build_analyst_report(normalized, timeframe_rows, observations)
    report["cache_status"] = "fresh"
    report["cache_age_seconds"] = 0.0
    with _ANALYST_CACHE_LOCK:
        _ANALYST_CACHE[normalized] = (time.monotonic(), report)
    return report

@app.get("/api/v1/analysis/multi-timeframe/{symbol}", tags=["analysis"])
def get_multi_timeframe_analysis(
    symbol: str,
    limit: int = Query(default=250, ge=50, le=500),
) -> dict:
    """Compare independently calculated Binance analysis across 15m, 1h, 4h, 6h and 1d candles."""
    results = []
    for interval in ("15m", "1h", "4h", "6h", "1d"):
        try:
            market = binance_adapter.get_klines(symbol, interval, limit)
            analysis = analyze_candles(market["candles"])
            results.append({
                "timeframe": interval, "exchange": market["exchange"],
                "source": market["source"], "source_url": market["source_url"],
                "received_at": market["received_at"], "candle_count": len(market["candles"]),
                "analysis_candle_count": analysis["sample_size"],
                "data_status": market["data_status"], "live_verified": False,
                "analysis": analysis,
            })
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ExchangeDataError as exc:
            results.append({
                "timeframe": interval, "exchange": "binance",
                "data_status": "unavailable", "live_verified": False,
                "error": str(exc), "upstream_status": exc.status_code,
                "retry_after": exc.retry_after,
            })
    successful = [item for item in results if "analysis" in item]
    if not successful:
        raise HTTPException(status_code=503, detail={"error": "No timeframe data could be retrieved.", "results": results})
    return {
        "schema_version": "1.0", "exchange": "binance", "symbol": symbol.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "timeframes": results,
        "limitations": ["Each timeframe is fetched independently and can have a different receipt time.", "Candle data is historical context and is not live-verified.", "No cross-exchange or cross-timeframe prediction is produced."],
    }


@app.get("/api/v1/research/summary/{symbol}", tags=["AI research"])
def get_research_summary(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=250, ge=50, le=500),
) -> dict:
    """Return a reproducible, provenance-rich research snapshot for AI clients."""
    try:
        trade = None
        trade_error = None
        try:
            trade = binance_adapter.get_recent_trade(symbol)
        except ExchangeDataError as exc:
            trade_error = {"source": "binance", "error": str(exc), "upstream_status": exc.status_code,
                           "retry_after": exc.retry_after}
        market = binance_adapter.get_klines(symbol, interval, limit)
        analysis = analyze_candles(market["candles"])
        generated_at = datetime.now(timezone.utc).isoformat()
        return {
            "schema_version": "1.0",
            "report_type": "market_research_summary",
            "generated_at": generated_at,
            "request": {"exchange": "binance", "symbol": market["symbol"], "timeframe": interval, "requested_candles": limit},
            "market_observation": trade,
            "candle_window": {
                "exchange": market["exchange"], "symbol": market["symbol"],
                "timeframe": market["timeframe"], "source": market["source"],
                "source_url": market["source_url"], "received_at": market["received_at"],
                "candle_count": len(market["candles"]),
                "analysis_candle_count": analysis["sample_size"],
                "first_candle_open": market["candles"][0]["open_time"],
                "last_candle_open": market["candles"][-1]["open_time"],
                "timestamp_semantics": market["timestamp_semantics"],
                "data_status": market["data_status"], "live_verified": False,
            },
            "technical_analysis": analysis,
            "data_quality": {
                "recent_trade_live_verified": bool(trade and trade["live_verified"]),
                "recent_trade_error": trade_error,
                "candle_live_verified": False,
                "status": "recent_trade_verified_candles_unverified" if trade and trade["live_verified"] else "market_event_not_freshly_verified",
            },
            "limitations": [
                "The candle window is historical OHLCV context; candle boundaries do not prove latest-trade freshness.",
                "Technical indicators are descriptive and are not predictions or trading instructions.",
                "This report is an on-demand snapshot and is not persisted as a research record.",
            ],
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc


@app.get("/api/v1/analysis/binance/{symbol}", tags=["analysis"])
def get_binance_analysis(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=250, ge=50, le=500),
) -> dict:
    """Calculate deterministic indicators from a single Binance candle response."""
    try:
        market = binance_adapter.get_klines(symbol, interval, limit)
        analysis = analyze_candles(market["candles"])
        return {
            "exchange": market["exchange"], "symbol": market["symbol"],
            "timeframe": market["timeframe"], "source": market["source"],
            "source_url": market["source_url"], "received_at": market["received_at"],
            "data_status": market["data_status"], "live_verified": False,
            "input_candles": len(market["candles"]), "analysis_candles": analysis["sample_size"], "analysis": analysis,
            "limitations": ["Indicators describe the returned historical candle window.", "No trading recommendation or price prediction is produced."],
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc, "binance") from exc
