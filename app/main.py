"""Initial API application.

This foundation intentionally reports market-data integrations as not configured
until a verified exchange adapter is implemented and tested.
"""
from datetime import datetime, timezone
import os

from fastapi import FastAPI

app = FastAPI(
    title="Crypto Live Data Network API",
    description=(
        "Source-aware cryptocurrency market-data and research API. "
        "Market feeds are not yet connected in this foundation release."
    ),
    version="0.1.0",
)


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    """Report application process health, not market-data availability."""
    return {
        "status": "ok",
        "service": "crypto-live-data-network-api",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "status": "not_configured",
            "live_verified": False,
        },
    }


@app.get("/api/v1/data-quality", tags=["data"])
def data_quality() -> dict:
    """Report the honest initial state of the data pipeline."""
    return {
        "status": "not_configured",
        "live_verified": False,
        "sources_configured": 0,
        "message": "No exchange data sources have been integrated yet.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
