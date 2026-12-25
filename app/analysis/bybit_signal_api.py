"""Public read-only Bybit Spot 1h/4h/6h research endpoint."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
import os
import re

from fastapi import APIRouter, HTTPException

from app.analysis.bybit_signal import TIMEFRAMES, build_bybit_signal_report

_BYBIT_SIGNAL_EXECUTOR = ThreadPoolExecutor(max_workers=16)
_BYBIT_SIGNAL_TIMEOUT_SECONDS = 12.0
_BYBIT_SIGNAL_CANDLE_LIMIT = 100


def create_bybit_signal_router(adapter, *, provider_access_enabled=None):
    """Create the Bybit signal router; provider access is disabled unless explicitly cleared.

    Tests may inject provider_access_enabled=True with a fake adapter. Production
    defaults to BYBIT_SIGNAL_DATA_ACCESS_ENABLED=false.
    """
    router = APIRouter()

    def _provider_is_enabled() -> bool:
        if provider_access_enabled is not None:
            return bool(provider_access_enabled() if callable(provider_access_enabled) else provider_access_enabled)
        return os.getenv("BYBIT_SIGNAL_DATA_ACCESS_ENABLED", "false").strip().lower() in {
            "1", "true", "yes", "on",
        }

    @router.get("/api/v1/analysis/bybit-signal/{symbol}", tags=["analysis"])
    def bybit_spot_signal_1h_4h_6h(symbol: str) -> dict:
        """Require three fresh Bybit Spot candle windows and a fresh same-venue trade."""
        normalized = symbol.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{5,30}", normalized) or not normalized.endswith(("USDT", "USDC", "USD")):
            raise HTTPException(status_code=422, detail="Use a supported Bybit Spot pair such as BTCUSDT.")
        if not _provider_is_enabled():
            raise HTTPException(
                status_code=503,
                detail={
                    "source": "bybit_spot",
                    "error": "Bybit Spot market-data access for this hosted AI signal endpoint is disabled pending written provider clearance.",
                    "data_status": "unavailable",
                    "provider_access_enabled": False,
                    "policy_gate": "provider_terms_review",
                    "terms_url": "https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf",
                },
            )
        futures = {
            interval: _BYBIT_SIGNAL_EXECUTOR.submit(
                adapter.get_klines, normalized, interval, _BYBIT_SIGNAL_CANDLE_LIMIT,
                "spot", timeout_seconds=6.0,
            )
            for interval in TIMEFRAMES
        }
        trade_future = _BYBIT_SIGNAL_EXECUTOR.submit(adapter.get_recent_trade, normalized, 30, "spot")
        all_futures = [*futures.values(), trade_future]
        done, pending = wait(all_futures, timeout=_BYBIT_SIGNAL_TIMEOUT_SECONDS)
        # Cancel work that has not started when the bundle deadline expires.
        # Running urllib requests retain their own finite adapter timeout.
        for future in pending:
            future.cancel()
        markets, errors = {}, []
        for interval, future in futures.items():
            if future not in done:
                errors.append({"timeframe": interval, "error": "Bybit candle request exceeded the 12-second bundle deadline."})
                continue
            try:
                markets[interval] = future.result()
            except Exception as exc:
                errors.append({"timeframe": interval, "error": str(exc)})
        trade = {}
        if trade_future in done:
            try:
                trade = trade_future.result()
            except Exception as exc:
                errors.append({"component": "recent_trade", "error": str(exc)})
        else:
            errors.append({"component": "recent_trade", "error": "Bybit recent-trade request exceeded the 12-second bundle deadline."})

        generated_at = datetime.now(timezone.utc).isoformat()
        report = build_bybit_signal_report(normalized, markets, trade, generated_at)
        report["api_contract"] = {
            "endpoint": "/api/v1/analysis/bybit-signal/{symbol}",
            "venue": "Bybit Spot only",
            "timeframes": list(TIMEFRAMES),
            "candle_limit": _BYBIT_SIGNAL_CANDLE_LIMIT,
            "max_trade_age_seconds": 30,
            "bundle_deadline_seconds": _BYBIT_SIGNAL_TIMEOUT_SECONDS,
            "cache_policy": "No candle or recent-trade response is cached by this endpoint.",
            "execution_enabled": False,
        }
        report["request_errors"] = errors
        return report

    return router
