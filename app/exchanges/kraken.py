"""Kraken public Spot market-data adapter (no credentials required)."""
from __future__ import annotations

from datetime import datetime, timezone
import http.client
from decimal import Decimal, InvalidOperation
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.exchanges.binance import ExchangeDataError


class KrakenAdapter:
    exchange = "kraken"
    source = "Kraken Spot public REST API"
    base_url = "https://api.kraken.com/0/public"

    def __init__(self, http_get=None, timeout_seconds: float = 6.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={"User-Agent": "CryptoLiveDataNetwork/0.1"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise ExchangeDataError(f"Kraken returned HTTP {exc.code}.", status_code=exc.code,
                                    retry_after=exc.headers.get("Retry-After")) from exc
        except (http.client.HTTPException, OSError) as exc:
            raise ExchangeDataError("Kraken response was interrupted or the network request failed.") from exc

    def get_ticker(self, pair: str) -> dict:
        normalized = pair.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a Kraken pair such as XBTUSD or ETHUSD.")
        url = f"{self.base_url}/Ticker?{urlencode({'pair': normalized})}"
        try:
            payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
        except ExchangeDataError:
            raise
        except (http.client.HTTPException, OSError) as exc:
            raise ExchangeDataError("Kraken response was interrupted before a complete payload was received.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Kraken returned malformed JSON.") from exc
        if not isinstance(payload, dict) or payload.get("error"):
            raise ExchangeDataError("Kraken returned an unsuccessful market-data response.")
        result = payload.get("result", {})
        if not isinstance(result, dict) or len(result) != 1:
            raise ExchangeDataError("Kraken returned no unique ticker for the requested pair.")
        key, row = next(iter(result.items()))
        def number(value, field):
            try:
                parsed = Decimal(str(value))
            except (InvalidOperation, ValueError) as exc:
                raise ExchangeDataError(f"Kraken returned invalid {field}.") from exc
            if not parsed.is_finite() or parsed < 0:
                raise ExchangeDataError(f"Kraken returned invalid {field}.")
            return str(parsed)
        if not isinstance(row, dict):
            raise ExchangeDataError("Kraken returned a malformed ticker.")
        try:
            last = number(row["c"][0], "last price")
            open_24h = Decimal(number(row["o"], "24h open"))
            last_decimal = Decimal(last)
            change = ((last_decimal / open_24h) - 1) * 100 if open_24h else Decimal("0")
        except (KeyError, IndexError, TypeError, InvalidOperation) as exc:
            raise ExchangeDataError("Kraken returned incomplete ticker fields.") from exc
        received = datetime.now(timezone.utc)
        return {
            "exchange": self.exchange, "symbol": normalized, "market_id": key,
            "last_price": last, "price_change_pct": str(change), "change_basis": "since_utc_daily_open",
            "base_volume_24h": number(row["v"][1], "24h volume"),
            "best_bid": number(row["b"][0], "best bid"),
            "best_ask": number(row["a"][0], "best ask"),
            "source": self.source, "source_url": url,
            "source_timestamp": None, "received_at": received.isoformat(),
            "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
            "timestamp_semantics": "Service receipt time only; ticker response does not provide a latest-trade event timestamp.",
            "fallback": None,
        }
