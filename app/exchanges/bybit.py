"""Bybit V5 public spot market-data adapter (no credentials required)."""
from __future__ import annotations

from datetime import datetime, timezone
import http.client
from decimal import Decimal, InvalidOperation
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.exchanges.binance import ExchangeDataError


class BybitAdapter:
    exchange = "bybit"
    source = "Bybit V5 public market-data API"
    base_url = "https://api.bybit.com"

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
            raise ExchangeDataError(f"Bybit returned HTTP {exc.code}.", status_code=exc.code,
                                    retry_after=exc.headers.get("Retry-After")) from exc
        except (http.client.HTTPException, OSError) as exc:
            raise ExchangeDataError("Bybit response was interrupted or the network request failed.") from exc

    def get_ticker(self, symbol: str, category: str = "spot") -> dict:
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category not in {"spot", "linear", "inverse"}:
            raise ValueError("category must be spot, linear, or inverse.")
        url = f"{self.base_url}/v5/market/tickers?{urlencode({'category': category, 'symbol': normalized})}"
        try:
            payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
        except ExchangeDataError:
            raise
        except (http.client.HTTPException, OSError) as exc:
            raise ExchangeDataError("Bybit response was interrupted before a complete payload was received.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Bybit returned malformed JSON.") from exc
        if not isinstance(payload, dict) or payload.get("retCode") != 0:
            raise ExchangeDataError("Bybit returned an unsuccessful market-data response.")
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict) or rows[0].get("symbol") != normalized:
            raise ExchangeDataError("Bybit returned no ticker for the requested symbol.")
        row = rows[0]
        def number(field, allow_negative=False):
            try:
                value = Decimal(str(row[field]))
            except (KeyError, InvalidOperation, ValueError) as exc:
                raise ExchangeDataError(f"Bybit returned invalid {field}.") from exc
            if not value.is_finite() or (value < 0 and not allow_negative):
                raise ExchangeDataError(f"Bybit returned invalid {field}.")
            return str(value)
        received = datetime.now(timezone.utc)
        return {
            "exchange": self.exchange, "category": category, "symbol": normalized,
            "last_price": number("lastPrice"), "price_change_pct": str(Decimal(number("price24hPcnt", allow_negative=True)) * 100), "change_basis": "rolling_24h",
            "base_volume_24h": number("volume24h"), "quote_volume_24h": number("turnover24h"),
            "source": self.source, "source_url": url,
            "source_timestamp": None, "received_at": received.isoformat(),
            "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
            "timestamp_semantics": "Service receipt time only; ticker response does not provide a latest-trade event timestamp.",
            "fallback": None,
        }
