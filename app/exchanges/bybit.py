"""Bybit V5 public spot market-data adapter (no credentials required)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from http.client import HTTPException as HTTPProtocolError
import json
import threading
import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.exchanges.binance import ExchangeDataError, strict_int


def _ok(payload) -> bool:
    """Bybit success is the integer 0; False and 0.0 are not accepted."""
    return isinstance(payload, dict) and type(payload.get("retCode")) is int and payload["retCode"] == 0


class BybitAdapter:
    exchange = "bybit"
    source = "Bybit V5 public market-data API"
    base_url = "https://api.bybit.com"

    def __init__(self, http_get=None, timeout_seconds: float = 6.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        # One process-local gate and cooldown cover all public Bybit endpoints.
        self._request_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._cooldown_status = 429

    @staticmethod
    def _retry_delay(value: str | None, status_code: int) -> float:
        if value:
            try:
                return max(1.0, min(86400.0, float(value.strip())))
            except (TypeError, ValueError):
                try:
                    retry_at = parsedate_to_datetime(value)
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=timezone.utc)
                    return max(1.0, min(86400.0, (retry_at - datetime.now(timezone.utc)).total_seconds()))
                except (TypeError, ValueError, OverflowError):
                    pass
        return 300.0 if status_code in (403, 451) else 120.0 if status_code == 418 else 60.0


    def _ensure_success(self, payload, endpoint: str) -> None:
        if _ok(payload):
            return
        code = payload.get("retCode") if isinstance(payload, dict) else None
        message = payload.get("retMsg") if isinstance(payload, dict) else None
        if type(code) is int and code in (10006, 10018):
            delay = 60.0
            with self._request_lock:
                self._cooldown_until = max(self._cooldown_until, time.monotonic() + delay)
                self._cooldown_status = 429
            raise ExchangeDataError(
                f"Bybit {endpoint} API rate limit reached (retCode {code}).",
                status_code=429, retry_after="60",
            )
        raise ExchangeDataError(
            f"Bybit returned an unsuccessful {endpoint} response"
            + (f": {message}" if message else "") + "."
        )

    def _get_json(self, url: str, timeout_seconds: float | None = None):
        budget = self.timeout_seconds if timeout_seconds is None else timeout_seconds
        if isinstance(budget, bool) or not isinstance(budget, (int, float)) or budget <= 0:
            raise ValueError("timeout_seconds must be positive.")
        started = time.monotonic()
        if not self._request_lock.acquire(timeout=budget):
            raise ExchangeDataError("Bybit request deadline expired while waiting for the shared request gate.")
        try:
            remaining_budget = budget - (time.monotonic() - started)
            if remaining_budget <= 0:
                raise ExchangeDataError("Bybit request deadline expired before upstream IO.")
            remaining = self._cooldown_until - time.monotonic()
            if remaining > 0:
                retry_after = str(max(1, int(remaining + 0.999)))
                raise ExchangeDataError(
                    "Bybit requests paused by the shared rate-limit cooldown.",
                    status_code=self._cooldown_status,
                    retry_after=retry_after,
                )
            try:
                raw = self._http_get(url, remaining_budget)
            except ExchangeDataError as exc:
                if exc.status_code in (403, 418, 429, 451):
                    delay = self._retry_delay(exc.retry_after, exc.status_code)
                    self._cooldown_until = time.monotonic() + delay
                    self._cooldown_status = exc.status_code
                    raise ExchangeDataError(
                        str(exc), status_code=exc.status_code,
                        retry_after=str(max(1, int(delay + 0.999))),
                    ) from exc
                raise
        finally:
            self._request_lock.release()
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Bybit returned malformed JSON.") from exc

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={"User-Agent": "CryptoLiveDataNetwork/0.1"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise ExchangeDataError(f"Bybit returned HTTP {exc.code}.", status_code=exc.code,
                                    retry_after=exc.headers.get("Retry-After")) from exc
        except (URLError, TimeoutError) as exc:
            raise ExchangeDataError("Unable to reach Bybit public market-data host.") from exc
        except (OSError, HTTPProtocolError) as exc:
            raise ExchangeDataError("Bybit connection failed while reading the response.") from exc

    def get_ticker(self, symbol: str, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category not in {"spot", "linear", "inverse"}:
            raise ValueError("category must be spot, linear, or inverse.")
        url = f"{self.base_url}/v5/market/tickers?{urlencode({'category': category, 'symbol': normalized})}"
        payload = self._get_json(url, timeout_seconds)
        self._ensure_success(payload, "ticker")
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if (not isinstance(rows, list) or not rows or not isinstance(rows[0], dict)
                or rows[0].get("symbol") != normalized):
            raise ExchangeDataError("Bybit returned no ticker for the requested symbol.")
        row = rows[0]
        def number(field, allow_negative=False, positive=False):
            try:
                value = Decimal(str(row[field]))
            except (KeyError, InvalidOperation, ValueError) as exc:
                raise ExchangeDataError(f"Bybit returned invalid {field}.") from exc
            if not value.is_finite() or (value < 0 and not allow_negative) or (positive and value == 0):
                raise ExchangeDataError(f"Bybit returned invalid {field}.")
            return str(value)
        received = datetime.now(timezone.utc)
        return {
            "exchange": self.exchange, "category": category, "symbol": normalized,
            "last_price": number("lastPrice", positive=True), "price_change_pct": str(Decimal(number("price24hPcnt", allow_negative=True)) * 100), "change_basis": "rolling_24h",
            "base_volume_24h": number("volume24h"), "quote_volume_24h": number("turnover24h"),
            "source": self.source, "source_url": url,
            "source_timestamp": None, "received_at": received.isoformat(),
            "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
            "timestamp_semantics": "Service receipt time only; ticker response does not provide a latest-trade event timestamp.",
            "fallback": None,
        }

    def get_recent_trade(self, symbol: str, max_age_seconds: int = 30, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        """Fetch the latest Bybit V5 trade and verify its exchange event timestamp."""
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category != "spot":
            raise ValueError("Recent trade observations are currently restricted to Bybit Spot.")
        if not isinstance(max_age_seconds, int) or isinstance(max_age_seconds, bool) or not 1 <= max_age_seconds <= 300:
            raise ValueError("max_age_seconds must be between 1 and 300.")

        url = f"{self.base_url}/v5/market/recent-trade?{urlencode({'category': category, 'symbol': normalized, 'limit': 1})}"
        payload = self._get_json(url, timeout_seconds)
        self._ensure_success(payload, "recent-trade")
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ExchangeDataError("Bybit returned no recent trade records.")

        parsed = []
        for row in rows:
            if not isinstance(row, dict) or row.get("symbol") != normalized:
                raise ExchangeDataError("Bybit recent trade did not match the requested symbol.")
            try:
                event_ms = strict_int(row["time"])
                price = Decimal(str(row["price"]))
                size = Decimal(str(row["size"]))
                trade_id = row["execId"]
                if not isinstance(trade_id, str):
                    raise ValueError("execId must be a string.")
                trade_id = trade_id.strip()
            except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError) as exc:
                raise ExchangeDataError("Bybit returned malformed recent-trade fields.") from exc
            if (event_ms <= 0 or not price.is_finite() or price <= 0
                    or not size.is_finite() or size <= 0 or not trade_id):
                raise ExchangeDataError("Bybit returned invalid recent-trade values.")
            try:
                event_time = datetime.fromtimestamp(event_ms / 1000, timezone.utc)
            except (OverflowError, OSError, ValueError) as exc:
                raise ExchangeDataError("Bybit returned an out-of-range recent-trade timestamp.") from exc
            parsed.append((event_time, event_ms, price, size, trade_id, row.get("side")))

        event_time, event_ms, price, size, trade_id, side = max(parsed, key=lambda item: item[1])
        received = datetime.now(timezone.utc)
        age_ms = int((received - event_time).total_seconds() * 1000)
        verified = -5000 <= age_ms <= max_age_seconds * 1000
        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "price": str(price),
            "size": str(size),
            "trade_id": trade_id,
            "side": side if isinstance(side, str) and side in {"Buy", "Sell"} else None,
            "source": self.source,
            "source_url": url,
            "source_timestamp": event_time.isoformat(),
            "received_at": received.isoformat(),
            "source_age_ms": age_ms,
            "timestamp_semantics": "Bybit recent-trade time is the exchange execution event timestamp in milliseconds.",
            "data_status": "verified_recent_trade" if verified else "stale_recent_trade",
            "live_verified": verified,
            "category": category,
        }

    def get_klines(self, symbol: str, interval: str, limit: int = 100, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        """Fetch Bybit V5 OHLCV candles without blending them with another venue."""
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category not in {"spot", "linear", "inverse"}:
            raise ValueError("category must be spot, linear, or inverse.")
        intervals = {
            "1m": ("1", 60), "3m": ("3", 180), "5m": ("5", 300),
            "15m": ("15", 900), "30m": ("30", 1800),
            "1h": ("60", 3600), "2h": ("120", 7200), "4h": ("240", 14400),
            "6h": ("360", 21600), "12h": ("720", 43200),
            "1d": ("D", 86400), "1w": ("W", 604800),
        }
        if interval not in intervals:
            raise ValueError("Unsupported Bybit candle interval.")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000.")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive when provided.")

        provider_interval, interval_seconds = intervals[interval]
        url = f"{self.base_url}/v5/market/kline?{urlencode({'category': category, 'symbol': normalized, 'interval': provider_interval, 'limit': limit})}"
        payload = self._get_json(url, timeout_seconds)
        self._ensure_success(payload, "kline")
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ExchangeDataError("Bybit returned no kline records.")
        if (result.get("symbol") not in (None, normalized)
                or result.get("category") not in (None, category)):
            raise ExchangeDataError("Bybit kline response did not match the request.")

        received = datetime.now(timezone.utc)
        try:
            server_time_ms = strict_int(payload["time"])
            if server_time_ms <= 0:
                raise ValueError("non-positive server time")
            server_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc)
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
            raise ExchangeDataError("Bybit kline response is missing a valid server timestamp.") from exc
        candles = []
        seen_starts = set()
        for row in rows:
            if not isinstance(row, list) or len(row) < 7:
                raise ExchangeDataError("Bybit returned a malformed kline record.")
            try:
                start_ms = strict_int(row[0])
                values = [Decimal(str(row[index])) for index in range(1, 6)]
                turnover = Decimal(str(row[6]))
            except (TypeError, ValueError, InvalidOperation) as exc:
                raise ExchangeDataError("Bybit returned invalid kline values or timestamps.") from exc
            opened, high, low, closed, volume = values
            if (start_ms < 0 or start_ms in seen_starts
                    or any(not value.is_finite() for value in values + [turnover])
                    or min(opened, high, low, closed) <= 0 or volume < 0 or turnover < 0
                    or high < max(opened, closed, low) or low > min(opened, closed, high)):
                raise ExchangeDataError("Bybit kline values are invalid or inconsistent.")
            seen_starts.add(start_ms)
            try:
                open_time = datetime.fromtimestamp(start_ms / 1000, timezone.utc)
                close_time = datetime.fromtimestamp(open_time.timestamp() + interval_seconds, timezone.utc)
            except (OverflowError, OSError, ValueError) as exc:
                raise ExchangeDataError("Bybit returned an out-of-range kline timestamp.") from exc
            close_time_ms = start_ms + interval_seconds * 1000
            candles.append({
                "open_time": open_time.isoformat(),
                "close_time": close_time.isoformat(),
                "close_time_ms": close_time_ms,
                "open": str(opened), "high": str(high), "low": str(low),
                "close": str(closed), "volume": str(volume),
                "quote_volume": str(turnover),
                "is_closed": close_time_ms <= server_time_ms,
            })
        candles.sort(key=lambda candle: candle["open_time"])
        return {
            "exchange": self.exchange, "category": category, "symbol": normalized,
            "timeframe": interval, "source": self.source, "source_url": url,
            "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": server_time_ms,
            "received_at": received.isoformat(),
            "source_age_ms": int((received - server_time).total_seconds() * 1000),
            "timestamp_semantics": "Bybit response-level time is the exchange server timestamp; kline startTime is the candle bucket opening time, and close_time is the calculated bucket boundary, not a latest-trade event timestamp.",
            "data_status": "timestamped_candles", "live_verified": False,
            "candles": candles, "candle_count": len(candles), "fallback": None,
        }

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={"User-Agent": "CryptoLiveDataNetwork/0.1"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise ExchangeDataError(f"Bybit returned HTTP {exc.code}.", status_code=exc.code,
                                    retry_after=exc.headers.get("Retry-After")) from exc
        except (URLError, TimeoutError) as exc:
            raise ExchangeDataError("Unable to reach Bybit public market-data host.") from exc
        except (OSError, HTTPProtocolError) as exc:
            raise ExchangeDataError("Bybit connection failed while reading the response.") from exc

    def get_ticker(self, symbol: str, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category not in {"spot", "linear", "inverse"}:
            raise ValueError("category must be spot, linear, or inverse.")
        url = f"{self.base_url}/v5/market/tickers?{urlencode({'category': category, 'symbol': normalized})}"
        payload = self._get_json(url, timeout_seconds)
        if not _ok(payload):
            raise ExchangeDataError("Bybit returned an unsuccessful market-data response.")
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if (not isinstance(rows, list) or not rows or not isinstance(rows[0], dict)
                or rows[0].get("symbol") != normalized):
            raise ExchangeDataError("Bybit returned no ticker for the requested symbol.")
        row = rows[0]
        def number(field, allow_negative=False, positive=False):
            try:
                value = Decimal(str(row[field]))
            except (KeyError, InvalidOperation, ValueError) as exc:
                raise ExchangeDataError(f"Bybit returned invalid {field}.") from exc
            if not value.is_finite() or (value < 0 and not allow_negative) or (positive and value == 0):
                raise ExchangeDataError(f"Bybit returned invalid {field}.")
            return str(value)
        received = datetime.now(timezone.utc)
        return {
            "exchange": self.exchange, "category": category, "symbol": normalized,
            "last_price": number("lastPrice", positive=True), "price_change_pct": str(Decimal(number("price24hPcnt", allow_negative=True)) * 100), "change_basis": "rolling_24h",
            "base_volume_24h": number("volume24h"), "quote_volume_24h": number("turnover24h"),
            "source": self.source, "source_url": url,
            "source_timestamp": None, "received_at": received.isoformat(),
            "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
            "timestamp_semantics": "Service receipt time only; ticker response does not provide a latest-trade event timestamp.",
            "fallback": None,
        }

    def get_recent_trade(self, symbol: str, max_age_seconds: int = 30, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        """Fetch the latest Bybit V5 trade and verify its exchange event timestamp."""
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category != "spot":
            raise ValueError("Recent trade observations are currently restricted to Bybit Spot.")
        if not isinstance(max_age_seconds, int) or isinstance(max_age_seconds, bool) or not 1 <= max_age_seconds <= 300:
            raise ValueError("max_age_seconds must be between 1 and 300.")

        url = f"{self.base_url}/v5/market/recent-trade?{urlencode({'category': category, 'symbol': normalized, 'limit': 1})}"
        payload = self._get_json(url, timeout_seconds)
        if not _ok(payload):
            message = payload.get("retMsg") if isinstance(payload, dict) else None
            raise ExchangeDataError(
                f"Bybit returned an unsuccessful recent-trade response{': ' + str(message) if message else ''}."
            )
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ExchangeDataError("Bybit returned no recent trade records.")

        parsed = []
        for row in rows:
            if not isinstance(row, dict) or row.get("symbol") != normalized:
                raise ExchangeDataError("Bybit recent trade did not match the requested symbol.")
            try:
                event_ms = strict_int(row["time"])
                price = Decimal(str(row["price"]))
                size = Decimal(str(row["size"]))
                trade_id = row["execId"]
                if not isinstance(trade_id, str):
                    raise ValueError("execId must be a string.")
                trade_id = trade_id.strip()
            except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError) as exc:
                raise ExchangeDataError("Bybit returned malformed recent-trade fields.") from exc
            if (event_ms <= 0 or not price.is_finite() or price <= 0
                    or not size.is_finite() or size <= 0 or not trade_id):
                raise ExchangeDataError("Bybit returned invalid recent-trade values.")
            try:
                event_time = datetime.fromtimestamp(event_ms / 1000, timezone.utc)
            except (OverflowError, OSError, ValueError) as exc:
                raise ExchangeDataError("Bybit returned an out-of-range recent-trade timestamp.") from exc
            parsed.append((event_time, event_ms, price, size, trade_id, row.get("side")))

        event_time, event_ms, price, size, trade_id, side = max(parsed, key=lambda item: item[1])
        received = datetime.now(timezone.utc)
        age_ms = int((received - event_time).total_seconds() * 1000)
        verified = -5000 <= age_ms <= max_age_seconds * 1000
        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "price": str(price),
            "size": str(size),
            "trade_id": trade_id,
            "side": side if isinstance(side, str) and side in {"Buy", "Sell"} else None,
            "source": self.source,
            "source_url": url,
            "source_timestamp": event_time.isoformat(),
            "received_at": received.isoformat(),
            "source_age_ms": age_ms,
            "timestamp_semantics": "Bybit recent-trade time is the exchange execution event timestamp in milliseconds.",
            "data_status": "verified_recent_trade" if verified else "stale_recent_trade",
            "live_verified": verified,
            "category": category,
        }

    def get_klines(self, symbol: str, interval: str, limit: int = 100, category: str = "spot", *, timeout_seconds: float | None = None) -> dict:
        """Fetch Bybit V5 OHLCV candles without blending them with another venue."""
        normalized = symbol.strip().upper()
        if not normalized.isalnum() or not 5 <= len(normalized) <= 30:
            raise ValueError("Use a venue-native Bybit symbol such as BTCUSDT.")
        if category not in {"spot", "linear", "inverse"}:
            raise ValueError("category must be spot, linear, or inverse.")
        intervals = {
            "1m": ("1", 60), "3m": ("3", 180), "5m": ("5", 300),
            "15m": ("15", 900), "30m": ("30", 1800),
            "1h": ("60", 3600), "2h": ("120", 7200), "4h": ("240", 14400),
            "6h": ("360", 21600), "12h": ("720", 43200),
            "1d": ("D", 86400), "1w": ("W", 604800),
        }
        if interval not in intervals:
            raise ValueError("Unsupported Bybit candle interval.")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000.")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive when provided.")

        provider_interval, interval_seconds = intervals[interval]
        url = f"{self.base_url}/v5/market/kline?{urlencode({'category': category, 'symbol': normalized, 'interval': provider_interval, 'limit': limit})}"
        payload = self._get_json(url, timeout_seconds)
        if not _ok(payload):
            message = payload.get("retMsg") if isinstance(payload, dict) else None
            raise ExchangeDataError(
                f"Bybit returned an unsuccessful kline response{': ' + str(message) if message else ''}."
            )
        result = payload.get("result")
        rows = result.get("list") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ExchangeDataError("Bybit returned no kline records.")
        if (result.get("symbol") not in (None, normalized)
                or result.get("category") not in (None, category)):
            raise ExchangeDataError("Bybit kline response did not match the request.")

        received = datetime.now(timezone.utc)
        try:
            server_time_ms = strict_int(payload["time"])
            if server_time_ms <= 0:
                raise ValueError("non-positive server time")
            server_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc)
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
            raise ExchangeDataError("Bybit kline response is missing a valid server timestamp.") from exc
        candles = []
        seen_starts = set()
        for row in rows:
            if not isinstance(row, list) or len(row) < 7:
                raise ExchangeDataError("Bybit returned a malformed kline record.")
            try:
                start_ms = strict_int(row[0])
                values = [Decimal(str(row[index])) for index in range(1, 6)]
                turnover = Decimal(str(row[6]))
            except (TypeError, ValueError, InvalidOperation) as exc:
                raise ExchangeDataError("Bybit returned invalid kline values or timestamps.") from exc
            opened, high, low, closed, volume = values
            if (start_ms < 0 or start_ms in seen_starts
                    or any(not value.is_finite() for value in values + [turnover])
                    or min(opened, high, low, closed) <= 0 or volume < 0 or turnover < 0
                    or high < max(opened, closed, low) or low > min(opened, closed, high)):
                raise ExchangeDataError("Bybit kline values are invalid or inconsistent.")
            seen_starts.add(start_ms)
            try:
                open_time = datetime.fromtimestamp(start_ms / 1000, timezone.utc)
                close_time = datetime.fromtimestamp(open_time.timestamp() + interval_seconds, timezone.utc)
            except (OverflowError, OSError, ValueError) as exc:
                raise ExchangeDataError("Bybit returned an out-of-range kline timestamp.") from exc
            close_time_ms = start_ms + interval_seconds * 1000
            candles.append({
                "open_time": open_time.isoformat(),
                "close_time": close_time.isoformat(),
                "close_time_ms": close_time_ms,
                "open": str(opened), "high": str(high), "low": str(low),
                "close": str(closed), "volume": str(volume),
                "quote_volume": str(turnover),
                "is_closed": close_time_ms <= server_time_ms,
            })
        candles.sort(key=lambda candle: candle["open_time"])
        return {
            "exchange": self.exchange, "category": category, "symbol": normalized,
            "timeframe": interval, "source": self.source, "source_url": url,
            "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": server_time_ms,
            "received_at": received.isoformat(),
            "source_age_ms": int((received - server_time).total_seconds() * 1000),
            "timestamp_semantics": "Bybit response-level time is the exchange server timestamp; kline startTime is the candle bucket opening time, and close_time is the calculated bucket boundary, not a latest-trade event timestamp.",
            "data_status": "timestamped_candles", "live_verified": False,
            "candles": candles, "candle_count": len(candles), "fallback": None,
        }

