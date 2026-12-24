"""Versioned API for source-aware cryptocurrency market data."""
from datetime import datetime, timezone
import os

from fastapi import FastAPI, HTTPException, Query

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError

app = FastAPI(
    title="Crypto Live Data Network API",
    description=(
        "Source-aware cryptocurrency market-data and research API. "
        "Binance Spot ticker and timestamped OHLCV candles are available. "
        "Candle boundary timestamps are not latest-trade event timestamps."
    ),
    version="0.3.0",
)

binance_adapter = BinanceSpotAdapter()


def _upstream_http_error(exc: ExchangeDataError) -> HTTPException:
    headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
    status_code = 503 if exc.status_code in (418, 429) else 502
    return HTTPException(
        status_code=status_code,
        detail={
            "source": "binance",
            "error": str(exc),
            "upstream_status": exc.status_code,
            "retry_after": exc.retry_after,
            "data_status": "unavailable",
        },
        headers=headers,
    )


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    """Report API process health separately from data verification."""
    return {
        "status": "ok",
        "service": "crypto-live-data-network-api",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "status": "partially_configured",
            "sources_configured": 1,
            "live_verified": False,
        },
    }


@app.get("/api/v1/data-quality", tags=["data"])
def data_quality() -> dict:
    """Report configured source readiness without overstating freshness."""
    return {
        "status": "partially_configured",
        "live_verified": False,
        "sources_configured": 1,
        "sources": [
            {
                "exchange": "binance",
                "status": "configured",
                "live_verified": False,
                "available_data": ["ticker_price", "ohlcv_klines"],
                "limitations": [
                    "The ticker/price response has no source event timestamp.",
                    "Kline open/close timestamps are candle boundaries, not latest-trade event timestamps.",
                ],
            }
        ],
        "message": "One public source adapter provides ticker prices and timestamped OHLCV candles; live freshness verification is not claimed.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/prices/{symbol}", tags=["market data"])
def get_price(symbol: str) -> dict:
    """Fetch one Binance Spot ticker price, preserving source and limitations."""
    try:
        return binance_adapter.get_price(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc) from exc


@app.get("/api/v1/candles/{symbol}", tags=["market data"])
def get_candles(
    symbol: str,
    interval: str = Query(default="1m", description="Binance Spot interval, e.g. 1m, 5m, 1h, 1d"),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    """Fetch venue-specific OHLCV candles; timestamps denote candle boundaries."""
    try:
        return binance_adapter.get_klines(symbol, interval, limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ExchangeDataError as exc:
        raise _upstream_http_error(exc) from exc
