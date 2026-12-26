"""Binance Spot public market-data adapter.

Public ticker and kline endpoints require no credentials. Ticker prices have
no exchange event timestamp; kline timestamps describe candle boundaries,
not the time of the latest trade.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import re
import threading
import time
from email.utils import parsedate_to_datetime
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


from app.provider_data_use import guarded_transport, require_provider_clearance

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
    intervals = {
        "1s", "1m", "3m", "5m", "15m", "30m", "1h", "2h",
        "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M",
    }

    def __init__(self, http_get: Callable[[str, float], bytes] | None = None,
                 timeout_seconds: float = 5.0,
                 min_request_interval_seconds: float = 0.15):
        if (
            isinstance(min_request_interval_seconds, bool)
            or not isinstance(min_request_interval_seconds, (int, float))
            or min_request_interval_seconds < 0
        ):
            raise ValueError("min_request_interval_seconds must be a non-negative number")
        self._http_get = guarded_transport("binance", http_get or self._default_http_get, ExchangeDataError)
        self.timeout_seconds = timeout_seconds
        self.min_request_interval_seconds = float(min_request_interval_seconds)
        # One shared gate for every Binance endpoint on this adapter instance.
        # The lock prevents parallel requests from racing past a newly set cooldown.
        self._request_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._cooldown_status = 429
        self._cooldown_store = None
        self._last_request_at = None
        self._server_time_cache_lock = threading.Lock()
        self._server_time_cache_ms = None
        self._server_time_cache_at = 0.0
        self._universe_snapshot_lock = threading.Lock()
        self._universe_snapshot_cache = None

    def configure_cooldown_store(self, store) -> None:
        """Attach a SQLite-like store exposing get/set_provider_cooldown."""
        self._cooldown_store = store

    def _refresh_persisted_cooldown(self) -> None:
        if self._cooldown_store is None:
            return
        try:
            state = self._cooldown_store.get_provider_cooldown(self.exchange)
        except Exception as exc:
            raise ExchangeDataError(
                "Binance Spot cooldown state is unavailable; upstream access is paused.",
                status_code=503,
            ) from exc
        if not state:
            return
        try:
            until_ms = int(state["cooldown_until_ms"])
            status = int(state.get("status_code") or 429)
        except (KeyError, TypeError, ValueError):
            raise ExchangeDataError(
                "Binance Spot cooldown state is malformed; upstream access is paused.",
                status_code=503,
            )
        remaining = max(0.0, until_ms / 1000.0 - time.time())
        if remaining > 0:
            self._cooldown_until = max(self._cooldown_until, time.monotonic() + remaining)
            self._cooldown_status = status

    @staticmethod
    def _retry_delay(value: str | None, status_code: int) -> float:
        """Parse Retry-After as seconds or an HTTP date; use a conservative fallback."""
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
        # Do not hammer an IP restriction when Binance omits Retry-After.
        return 300.0 if status_code in (403, 451) else 120.0 if status_code == 418 else 60.0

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

    def _get_json(self, url: str, timeout_seconds: float | None = None):
        # Serialize Binance REST calls per process and enforce one adapter-wide
        # cooldown, so a 429/418 on one endpoint pauses every endpoint.
        with self._request_lock:
            self._refresh_persisted_cooldown()
            now = time.monotonic()
            remaining = self._cooldown_until - now
            if remaining > 0:
                retry_after = str(max(1, int(remaining + 0.999)))
                raise ExchangeDataError(
                    "Binance requests paused by the shared rate-limit cooldown.",
                    status_code=self._cooldown_status,
                    retry_after=retry_after,
                )
            if self._last_request_at is not None and self.min_request_interval_seconds:
                elapsed = now - self._last_request_at
                wait_seconds = self.min_request_interval_seconds - elapsed
                if wait_seconds > 0:
                    time.sleep(wait_seconds)
            self._last_request_at = time.monotonic()
            try:
                raw = self._http_get(url, self.timeout_seconds if timeout_seconds is None else timeout_seconds)
            except ExchangeDataError as exc:
                if exc.status_code in (403, 418, 429, 451):
                    delay = self._retry_delay(exc.retry_after, exc.status_code)
                    self._cooldown_until = time.monotonic() + delay
                    self._cooldown_status = exc.status_code
                    retry_after = str(max(1, int(delay + 0.999)))
                    if self._cooldown_store is not None:
                        try:
                            self._cooldown_store.set_provider_cooldown(
                                self.exchange,
                                int((time.time() + delay) * 1000),
                                exc.status_code,
                                str(exc),
                            )
                        except Exception as persist_exc:
                            raise ExchangeDataError(
                                "Binance Spot cooldown could not be persisted; upstream access is failing closed.",
                                status_code=503,
                                retry_after=retry_after,
                            ) from persist_exc
                    raise ExchangeDataError(
                        str(exc), status_code=exc.status_code,
                        retry_after=retry_after,
                    ) from exc
                raise

        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Binance returned malformed JSON.") from exc

    def get_server_time_ms(
        self, timeout_seconds: float | None = None, *, force_refresh: bool = False
    ) -> int:
        """Return Binance server time; optionally bypass the short cache for validation."""
        require_provider_clearance("binance", ExchangeDataError)
        if not isinstance(force_refresh, bool):
            raise ValueError("force_refresh must be a boolean.")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive when provided.")
        with self._server_time_cache_lock:
            now = time.monotonic()
            if (not force_refresh and self._server_time_cache_ms is not None
                    and now - self._server_time_cache_at < 5):
                return self._server_time_cache_ms
            url = f"{self.base_url}/api/v3/time"
            payload = self._get_json(url, timeout_seconds=timeout_seconds)
            if not isinstance(payload, dict) or isinstance(payload.get("serverTime"), bool):
                raise ExchangeDataError("Binance returned an invalid server-time response.")
            try:
                server_time_ms = int(payload["serverTime"])
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ExchangeDataError("Binance returned an invalid server-time value.") from exc
            if server_time_ms <= 0:
                raise ExchangeDataError("Binance returned a non-positive server-time value.")
            self._server_time_cache_ms = server_time_ms
            self._server_time_cache_at = time.monotonic()
            return server_time_ms

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        normalized = symbol.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized):
            raise ValueError("Invalid symbol format. Use a venue-native pair such as BTCUSDT.")
        return normalized

    @staticmethod
    def _decimal(value, field: str, *, positive: bool = False) -> str:
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ExchangeDataError(f"Binance response contains an invalid {field}.") from exc
        if not number.is_finite() or (positive and number <= 0) or (not positive and number < 0):
            raise ExchangeDataError(f"Binance response contains an invalid {field}.")
        return str(number)

    def get_spot_universe_snapshot(self) -> dict:
        """Fetch one spot-market catalogue and one 24h ticker snapshot.

        This is a bounded two-request collector. It is intentionally separate
        from candle/trade verification and its result is never live_verified.
        Callers must enforce the owner/provider-access gate before invoking it.
        """
        require_provider_clearance("binance", ExchangeDataError)
        with self._universe_snapshot_lock:
            now = time.monotonic()
            cached = self._universe_snapshot_cache
            if cached is not None and now - cached[0] < 300:
                return {
                    **cached[1],
                    "cache_status": "cached",
                    "cache_age_seconds": round(now - cached[0], 3),
                }

            exchange_info_url = f"{self.base_url}/api/v3/exchangeInfo"
            ticker_url = f"{self.base_url}/api/v3/ticker/24hr"
            exchange_info = self._get_json(exchange_info_url)
            ticker_rows = self._get_json(ticker_url)
            markets = exchange_info.get("symbols") if isinstance(exchange_info, dict) else None
            if not isinstance(markets, list) or not markets:
                raise ExchangeDataError("Binance returned an invalid or empty Spot market catalogue.")
            if not isinstance(ticker_rows, list) or not ticker_rows:
                raise ExchangeDataError("Binance returned an invalid or empty 24-hour Spot ticker snapshot.")
            received_at = datetime.now(timezone.utc).isoformat()
            snapshot = {
                "exchange": self.exchange,
                "source": self.source,
                "market_source_url": exchange_info_url,
                "ticker_source_url": ticker_url,
                "received_at": received_at,
                "markets": markets,
                "tickers": ticker_rows,
                "request_count": 2,
                "data_status": "exchange_ticker_snapshot_unverified",
                "live_verified": False,
                "timestamp_semantics": (
                    "Service receipt time for the bulk ticker response; the response "
                    "does not provide a latest-trade event timestamp for every pair."
                ),
                "cache_status": "fresh",
                "cache_age_seconds": 0,
            }
            self._universe_snapshot_cache = (time.monotonic(), snapshot)
            return snapshot

    def get_recent_trade(self, symbol: str, max_age_seconds: int = 30) -> dict:
        """Fetch the latest public trade and verify freshness against its event time."""
        require_provider_clearance("binance", ExchangeDataError)
        normalized = self._validate_symbol(symbol)
        if not isinstance(max_age_seconds, int) or isinstance(max_age_seconds, bool) or not 1 <= max_age_seconds <= 300:
            raise ValueError("max_age_seconds must be between 1 and 300")
        params = urlencode({"symbol": normalized, "limit": 1})
        url = f"{self.base_url}/api/v3/trades?{params}"
        payload = self._get_json(url)
        if not isinstance(payload, list) or not payload:
            raise ExchangeDataError("Binance returned no recent trade records.")
        trade = payload[-1]
        if not isinstance(trade, dict):
            raise ExchangeDataError("Binance returned a malformed trade record.")
        if trade.get("symbol") not in (None, normalized):
            raise ExchangeDataError("Binance trade response did not match the requested symbol.")
        if isinstance(trade.get("time"), bool) or isinstance(trade.get("id"), bool):
            raise ExchangeDataError("Binance returned invalid trade metadata.")
        try:
            event_ms = int(trade["time"])
            trade_id = int(trade["id"])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ExchangeDataError("Binance returned invalid trade metadata.") from exc
        if event_ms <= 0 or trade_id < 0:
            raise ExchangeDataError("Binance returned invalid trade metadata.")
        received = datetime.now(timezone.utc)
        try:
            event_time = datetime.fromtimestamp(event_ms / 1000, timezone.utc)
        except (OverflowError, OSError, ValueError) as exc:
            raise ExchangeDataError("Binance returned an out-of-range trade timestamp.") from exc
        age_ms = int((received - event_time).total_seconds() * 1000)
        verified = -5000 <= age_ms <= max_age_seconds * 1000
        return {
            "exchange": self.exchange, "symbol": normalized,
            "price": self._decimal(trade.get("price"), "trade price", positive=True),
            "size": self._decimal(trade.get("qty"), "trade quantity", positive=True),
            "trade_id": trade_id, "source": self.source, "source_url": url,
            "source_timestamp": event_time.isoformat(), "received_at": received.isoformat(),
            "data_status": "verified_recent_trade" if verified else "stale_trade",
            "live_verified": verified,
            "freshness": {"age_ms": age_ms, "max_age_ms": max_age_seconds * 1000,
                          "reason": "Latest public trade event timestamp compared with service receipt time."},
            "fallback": None,
        }

    def get_24h_stats(self, symbol: str) -> dict:
        """Fetch Binance rolling 24-hour ticker statistics; no event freshness is claimed."""
        require_provider_clearance("binance", ExchangeDataError)
        normalized = self._validate_symbol(symbol)
        url = f"{self.base_url}/api/v3/ticker/24hr?{urlencode({'symbol': normalized})}"
        payload = self._get_json(url)
        if not isinstance(payload, dict) or payload.get("symbol") != normalized:
            raise ExchangeDataError("Binance 24-hour response did not match the requested symbol.")

        def signed_decimal(value, field):
            try:
                number = Decimal(str(value))
            except (InvalidOperation, ValueError) as exc:
                raise ExchangeDataError(f"Binance response contains invalid {field}.") from exc
            if not number.is_finite():
                raise ExchangeDataError(f"Binance response contains invalid {field}.")
            return str(number)

        try:
            window_start = int(payload["openTime"])
            window_end = int(payload["closeTime"])
            trade_count = int(payload["count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ExchangeDataError("Binance returned invalid 24-hour window metadata.") from exc
        if window_start < 0 or window_end < window_start or trade_count < 0:
            raise ExchangeDataError("Binance returned invalid 24-hour window metadata.")
        received = datetime.now(timezone.utc)
        return {
            "exchange": self.exchange, "symbol": normalized,
            "price_change": signed_decimal(payload.get("priceChange"), "price change"),
            "price_change_percent": signed_decimal(payload.get("priceChangePercent"), "price change percent"),
            "weighted_average_price": self._decimal(payload.get("weightedAvgPrice"), "weighted average price", positive=True),
            "open_price": self._decimal(payload.get("openPrice"), "open price", positive=True),
            "high_price": self._decimal(payload.get("highPrice"), "high price", positive=True),
            "low_price": self._decimal(payload.get("lowPrice"), "low price", positive=True),
            "last_price": self._decimal(payload.get("lastPrice"), "last price", positive=True),
            "base_volume": self._decimal(payload.get("volume"), "base volume"),
            "quote_volume": self._decimal(payload.get("quoteVolume"), "quote volume"),
            "trade_count": trade_count,
            "window_start": datetime.fromtimestamp(window_start / 1000, timezone.utc).isoformat(),
            "window_end": datetime.fromtimestamp(window_end / 1000, timezone.utc).isoformat(),
            "source": self.source, "source_url": url,
            "source_timestamp": None, "received_at": received.isoformat(),
            "data_status": "rolling_24h_statistics_unverified",
            "live_verified": False,
            "freshness": {"age_ms": None, "reason": "The rolling 24-hour ticker has window boundaries but no latest-trade event timestamp."},
            "fallback": None,
        }

    def get_price(self, symbol: str) -> dict:
        require_provider_clearance("binance", ExchangeDataError)
        normalized = self._validate_symbol(symbol)
        url = f"{self.base_url}/api/v3/ticker/price?{urlencode({'symbol': normalized})}"
        payload = self._get_json(url)

        if not isinstance(payload, dict) or payload.get("symbol") != normalized:
            raise ExchangeDataError("Binance response did not match the requested symbol.")

        price = self._decimal(payload.get("price"), "price", positive=True)
        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "price": price,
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

    def get_klines(self, symbol: str, interval: str, limit: int = 100, *, server_time_ms: int | None = None, timeout_seconds: float | None = None) -> dict:
        require_provider_clearance("binance", ExchangeDataError)
        normalized = self._validate_symbol(symbol)
        if interval not in self.intervals:
            raise ValueError(f"Unsupported Binance kline interval: {interval}")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        if server_time_ms is not None and (
            isinstance(server_time_ms, bool) or not isinstance(server_time_ms, int) or server_time_ms <= 0
        ):
            raise ValueError("server_time_ms must be a positive integer when provided.")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be positive when provided.")

        params = urlencode({"symbol": normalized, "interval": interval, "limit": limit})
        url = f"{self.base_url}/api/v3/klines?{params}"
        payload = self._get_json(url, timeout_seconds=timeout_seconds)
        if not isinstance(payload, list) or not payload:
            raise ExchangeDataError("Binance returned no kline records.")
        
        received_at = datetime.now(timezone.utc)
        completion_time_ms = server_time_ms if server_time_ms is not None else int(received_at.timestamp() * 1000)
        completion_time_reference = "exchange_server_time" if server_time_ms is not None else "local_receipt_time"
        candles = []
        previous_open = None
        for row in payload:
            if not isinstance(row, list) or len(row) < 11:
                raise ExchangeDataError("Binance returned a malformed kline record.")
            try:
                open_ms, close_ms = int(row[0]), int(row[6])
            except (TypeError, ValueError) as exc:
                raise ExchangeDataError("Binance returned invalid kline timestamps.") from exc
            if open_ms < 0 or close_ms < open_ms or (previous_open is not None and open_ms <= previous_open):
                raise ExchangeDataError("Binance kline timestamps are invalid or not chronological.")
            previous_open = open_ms
            candles.append({
                "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
                "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
                "open": self._decimal(row[1], "open", positive=True),
                "high": self._decimal(row[2], "high", positive=True),
                "low": self._decimal(row[3], "low", positive=True),
                "close": self._decimal(row[4], "close", positive=True),
                "volume": self._decimal(row[5], "base volume"),
                "quote_volume": self._decimal(row[7], "quote volume"),
                "trade_count": int(row[8]),
                "taker_buy_base_volume": self._decimal(row[9], "taker buy base volume"),
                "taker_buy_quote_volume": self._decimal(row[10], "taker buy quote volume"),
                "is_closed": close_ms < completion_time_ms,
            })

        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "timeframe": interval,
            "source": self.source,
            "source_url": url,
            "received_at": received_at.isoformat(),
            "completion_time_reference": completion_time_reference,
            "completion_time_timestamp": (
                datetime.fromtimestamp(completion_time_ms / 1000, timezone.utc).isoformat()
            ),
            "timestamp_semantics": "open_time and close_time are candle boundaries in Unix milliseconds converted to UTC; they are not latest-trade event timestamps",
            "data_status": "timestamped_candles",
            "live_verified": False,
            "candles": candles,
            "fallback": None,
        }
