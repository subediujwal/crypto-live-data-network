"""Versioned API for source-aware cryptocurrency market data."""
from datetime import datetime, timezone
import os

from fastapi import FastAPI, HTTPException

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError

app = FastAPI(
    title="Crypto Live Data Network API",
    description=(
        "Source-aware cryptocurrency market-data and research API. "
        "Binance public Spot ticker access is implemented; its ticker response "
        "does not provide an event timestamp, so it is not labelled verified live."
    ),
    version="0.2.0",
)

binance_adapter = BinanceSpotAdapter()


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    """Report API process health separately from data verification."""
    return {
        "status": "ok",
        "service": "crypto-live-data-network-api",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "status": "unverified",
            "sources_configured": 1,
            "live_verified": False,
        },
    }


@app.get("/api/v1/data-quality", tags=["data"])
def data_quality() -> dict:
    """Report configured source readiness without overstating freshness."""
    return {
        "status": "unverified",
        "live_verified": False,
        "sources_configured": 1,
        "sources": [
            {
                "exchange": "binance",
                "status": "configured",
                "live_verified": False,
                "limitation": (
                    "The ticker/price response has no source event timestamp; "
                    "receipt time alone cannot prove event freshness."
                ),
            }
        ],
        "message": "One public source adapter is configured; timestamp verification is not available for this ticker endpoint.",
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
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        status_code = 503 if exc.status_code in (418, 429) else 502
        raise HTTPException(
            status_code=status_code,
            detail={
                "source": "binance",
                "error": str(exc),
                "upstream_status": exc.status_code,
                "retry_after": exc.retry_after,
                "data_status": "unavailable",
            },
            headers=headers,
        ) from exc
