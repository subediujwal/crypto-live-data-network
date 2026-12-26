"""Coinbase public market-data adapter with explicit candle timestamp semantics."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.exchanges.binance import ExchangeDataError
from app.exchanges.cooldown import RateLimitCooldown


class CoinbaseAdapter:
    exchange = "coinbase"
    source = "Coinbase Advanced Trade public market-data API"
    base_url = "https://api.coinbase.com"

    granularities = {
        "ONE_MINUTE": 60, "FIVE_MINUTE": 300, "FIFTEEN_MINUTE": 900,
        "THIRTY_MINUTE": 1800, "ONE_HOUR": 3600, "TWO_HOUR": 7200,
        "FOUR_HOUR": 14400, "SIX_HOUR": 21600, "ONE_DAY": 86400,
    }

    def __init__(self, http_get=None, timeout_seconds: float = 6.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        self._cooldown = RateLimitCooldown()

    def _fetch(self, url: str) -> bytes:
        return self._cooldown.call(
            lambda: self._http_get(url, self.timeout_seconds),
            lambda wait: ExchangeDataError(
                "Coinbase rate limit cooldown is active.", status_code=429, retry_after=wait),
        )

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={"User-Agent": "CryptoLiveDataNetwork/0.1"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            retry_after = exc.headers.get("Retry-After")
            raise ExchangeDataError(
                f"Coinbase returned HTTP {exc.code}.",
                status_code=exc.code, retry_after=retry_after,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise ExchangeDataError("Unable to reach Coinbase public market-data host.") from exc

    def _json(self, url: str):
        try:
            return json.loads(self._fetch(url).decode("utf-8"))
        except ExchangeDataError:
            raise
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Coinbase returned malformed JSON.") from exc

    @staticmethod
    def _product_id(product_id: str) -> str:
        value = product_id.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{2,15}-[A-Z0-9]{2,15}", value):
            raise ValueError("Invalid Coinbase product ID. Use a venue-native pair such as BTC-USD.")
        return value

    @staticmethod
    def _decimal(value, field: str, *, positive: bool = False) -> str:
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ExchangeDataError(f"Coinbase response contains invalid {field}.") from exc
        if not number.is_finite() or (positive and number <= 0) or (not positive and number < 0):
            raise ExchangeDataError(f"Coinbase response contains invalid {field}.")
        return str(number)

    def get_recent_trade(self, product_id: str, max_age_seconds: int = 30) -> dict:
        """Fetch recent public market trades and verify the newest exchange event."""
        product = self._product_id(product_id)
        if not isinstance(max_age_seconds, int) or isinstance(max_age_seconds, bool) or not 1 <= max_age_seconds <= 300:
            raise ValueError("max_age_seconds must be between 1 and 300")
        params = urlencode({"limit": 10})
        url = f"{self.base_url}/api/v3/brokerage/market/products/{product}/ticker?{params}"
        payload = self._json(url)
        trades = payload.get("trades") if isinstance(payload, dict) else None
        if not isinstance(trades, list) or not trades:
            raise ExchangeDataError("Coinbase returned no recent market trades.")
        parsed = []
        for trade in trades:
            if not isinstance(trade, dict) or trade.get("product_id") != product:
                raise ExchangeDataError("Coinbase trade response did not match the requested product.")
            try:
                event_time = datetime.fromisoformat(str(trade["time"]).replace("Z", "+00:00"))
            except (KeyError, TypeError, ValueError) as exc:
                raise ExchangeDataError("Coinbase returned an invalid trade timestamp.") from exc
            if event_time.tzinfo is None:
                raise ExchangeDataError("Coinbase trade timestamp has no timezone.")
            parsed.append((event_time.astimezone(timezone.utc), trade))
        event_time, trade = max(parsed, key=lambda item: item[0])
        trade_id = str(trade.get("trade_id", ""))
        if not trade_id:
            raise ExchangeDataError("Coinbase trade response omitted its trade ID.")
        received = datetime.now(timezone.utc)
        age_ms = int((received - event_time).total_seconds() * 1000)
        verified = -5000 <= age_ms <= max_age_seconds * 1000
        best_bid = self._decimal(payload.get("best_bid"), "best bid", positive=True) if payload.get("best_bid") is not None else None
        best_ask = self._decimal(payload.get("best_ask"), "best ask", positive=True) if payload.get("best_ask") is not None else None
        if best_bid is not None and best_ask is not None and Decimal(best_bid) > Decimal(best_ask):
            raise ExchangeDataError("Coinbase best bid exceeds best ask.")
        return {
            "exchange": self.exchange, "symbol": product,
            "price": self._decimal(trade.get("price"), "trade price", positive=True),
            "size": self._decimal(trade.get("size"), "trade size", positive=True),
            "trade_id": trade_id,
            "best_bid": best_bid, "best_ask": best_ask,
            "source": self.source, "source_url": url,
            "source_timestamp": event_time.isoformat(), "received_at": received.isoformat(),
            "data_status": "verified_recent_trade" if verified else "stale_trade",
            "live_verified": verified,
            "freshness": {"age_ms": age_ms, "max_age_ms": max_age_seconds * 1000,
                          "reason": "Newest public trade event timestamp compared with service receipt time."},
            "fallback": None,
        }

    def get_candles(self, product_id: str, granularity: str, start: int, end: int) -> dict:
        product = self._product_id(product_id)
        if granularity not in self.granularities:
            raise ValueError("Unsupported Coinbase granularity.")
        if any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in (start, end)):
            raise ValueError("start and end must be non-negative Unix timestamps in seconds.")
        seconds = self.granularities[granularity]
        if end <= start:
            raise ValueError("end must be greater than start.")
        if end - start > seconds * 349:
            raise ValueError("Requested time window exceeds Coinbase's 350-candle limit.")

        params = urlencode({"start": start, "end": end, "granularity": granularity})
        url = f"{self.base_url}/api/v3/brokerage/market/products/{product}/candles?{params}"
        payload = self._json(url)
        rows = payload.get("candles") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ExchangeDataError("Coinbase returned no candle records.")

        received = datetime.now(timezone.utc)
        candles = []
        seen_starts = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ExchangeDataError("Coinbase returned a malformed candle.")
            try:
                opened = int(row["start"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ExchangeDataError("Coinbase returned an invalid candle start timestamp.") from exc
            if opened < 0 or opened in seen_starts:
                raise ExchangeDataError("Coinbase candle timestamps are invalid or duplicated.")
            seen_starts.add(opened)
            candles.append({
                "open_time": datetime.fromtimestamp(opened, timezone.utc).isoformat(),
                "close_time": datetime.fromtimestamp(opened + seconds, timezone.utc).isoformat(),
                "open": self._decimal(row.get("open"), "open", positive=True),
                "high": self._decimal(row.get("high"), "high", positive=True),
                "low": self._decimal(row.get("low"), "low", positive=True),
                "close": self._decimal(row.get("close"), "close", positive=True),
                "volume": self._decimal(row.get("volume"), "volume"),
                "is_closed": opened + seconds <= int(received.timestamp()),
            })

        candles.sort(key=lambda candle: candle["open_time"])
        return {
            "exchange": self.exchange, "symbol": product, "timeframe": granularity,
            "source": self.source, "source_url": url,
            "received_at": received.isoformat(),
            "timestamp_semantics": "start is the candle bucket opening time in Unix seconds; close_time is the calculated bucket boundary, not a latest-trade timestamp",
            "data_status": "timestamped_candles", "live_verified": False,
            "candles": candles, "fallback": None,
        }
