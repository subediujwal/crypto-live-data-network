"""Binance Spot public market-data adapter.

This adapter uses Binance's unauthenticated market-data-only REST host.
It intentionally does not claim timestamp-verified live data for ticker/price,
because that response does not include an exchange event timestamp.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ExchangeDataError(RuntimeError):
    """A source request failed or returned an invalid market-data payload."""

    def __init__(self, message: str, *, status_code: int | None = None,
                 retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class BinanceSpotAdapter:
    exchange = "binance"
    source = "Binance Spot public REST API"
    base_url = "https://data-api.binance.vision"

    def __init__(self, http_get: Callable[[str, float], bytes] | None = None,
                 timeout_seconds: float = 5.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={"User-Agent": "CryptoLiveDataNetwork/0.1"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            retry_after = exc.headers.get("Retry-After")
            if exc.code in (418, 429):
                raise ExchangeDataError(
                    "Binance rate limit or IP restriction response.",
                    status_code=exc.code,
                    retry_after=retry_after,
                ) from exc
            raise ExchangeDataError(
                f"Binance returned HTTP {exc.code}.", status_code=exc.code
            ) from exc
        except URLError as exc:
            raise ExchangeDataError("Unable to reach Binance public market-data host.") from exc
        except TimeoutError as exc:
            raise ExchangeDataError("Binance request timed out.") from exc

    def get_price(self, symbol: str) -> dict:
        normalized = symbol.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized):
            raise ValueError("Invalid symbol format. Use a venue-native pair such as BTCUSDT.")

        url = f"{self.base_url}/api/v3/ticker/price?{urlencode({'symbol': normalized})}"
        try:
            raw = self._http_get(url, self.timeout_seconds)
            payload = json.loads(raw.decode("utf-8"))
        except ExchangeDataError:
            raise
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Binance returned malformed JSON.") from exc

        if not isinstance(payload, dict) or payload.get("symbol") != normalized:
            raise ExchangeDataError("Binance response did not match the requested symbol.")

        try:
            price = Decimal(str(payload["price"]))
        except (KeyError, InvalidOperation, ValueError) as exc:
            raise ExchangeDataError("Binance response contains an invalid price.") from exc

        if not price.is_finite() or price <= 0:
            raise ExchangeDataError("Binance response contains a non-positive or non-finite price.")

        # ticker/price has no source event timestamp. received_at is our
        # ingestion timestamp, not an exchange event time.
        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "price": str(price),
            "quote_currency": None,
            "source": self.source,
            "source_url": url,
            "source_timestamp": None,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "timeframe": None,
            "data_status": "unverified",
            "live_verified": False,
            "freshness": {
                "age_ms": None,
                "reason": "Ticker response has no source event timestamp; receipt time is not proof of exchange-event freshness.",
            },
            "fallback": None,
        }
