"""Binance Spot public market-data adapter.

Public ticker and kline endpoints require no credentials. Ticker prices have
no exchange event timestamp; kline timestamps describe candle boundaries,
not the time of the latest trade.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import http.client
import math
import re
import threading
import time
from email.utils import parsedate_to_datetime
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
    intervals = {
        "1s", "1m", "3m", "5m", "15m", "30m", "1h", "2h",
        "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M",
    }

    def __init__(self, http_get: Callable[[str, float], bytes] | None = None,
                 timeout_seconds: float = 5.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        # One shared gate for every Binance endpoint on this adapter instance.
        # The lock prevents parallel requests from racing past a newly set cooldown.
        self._request_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._cooldown_status = 429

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
        return 120.0 if status_code == 418 else 60.0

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
        except (http.client.HTTPException, OSError) as exc:
            raise ExchangeDataError("Binance response was interrupted or the network request failed.") from exc

    def _get_json(self, url: str):
        # Serialize Binance REST calls per process and enforce one adapter-wide
        # cooldown, so a 429/418 on one endpoint pauses every endpoint.
        with self._request_lock:
            now = time.monotonic()
            remaining = self._cooldown_until - now
            if remaining > 0:
                retry_after = str(max(1, int(remaining + 0.999)))
                raise ExchangeDataError(
                    "Binance requests paused by the shared rate-limit cooldown.",
                    status_code=self._cooldown_status,
                    retry_after=retry_after,
                )
            try:
                raw = self._http_get(url, self.timeout_seconds)
            except (http.client.HTTPException, OSError) as exc:
                raise ExchangeDataError("Binance response was interrupted before a complete payload was received.") from exc
            except ExchangeDataError as exc:
                if exc.status_code in (418, 429):
                    delay = self._retry_delay(exc.retry_after, exc.status_code)
                    self._cooldown_until = time.monotonic() + delay
                    self._cooldown_status = exc.status_code
                    raise ExchangeDataError(
                        str(exc), status_code=exc.status_code,
                        retry_after=str(max(1, int(delay + 0.999))),
                    ) from exc
                raise

        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExchangeDataError("Binance returned malformed JSON.") from exc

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

    def get_recent_trade(self, symbol: str, max_age_seconds: int = 30) -> dict:
        """Fetch the latest public trade and verify freshness against its event time."""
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
        try:
            event_ms = int(trade["time"])
            trade_id = int(trade["id"])
        except (KeyError, TypeError, ValueError) as exc:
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

    def get_klines(
        self, symbol: str, interval: str, limit: int = 100,
        start_time_ms: int | None = None, end_time_ms: int | None = None,
    ) -> dict:
        normalized = self._validate_symbol(symbol)
        if interval not in self.intervals:
            raise ValueError(f"Unsupported Binance kline interval: {interval}")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        for field, value in (("start_time_ms", start_time_ms), ("end_time_ms", end_time_ms)):
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                raise ValueError(f"{field} must be a non-negative Unix timestamp in milliseconds.")
        if start_time_ms is not None and end_time_ms is not None and end_time_ms <= start_time_ms:
            raise ValueError("end_time_ms must be greater than start_time_ms.")

        params = {"symbol": normalized, "interval": interval, "limit": limit}
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        params = urlencode(params)
        url = f"{self.base_url}/api/v3/klines?{params}"
        payload = self._get_json(url)
        if not isinstance(payload, list) or not payload:
            raise ExchangeDataError("Binance returned no kline records.")
        
        received_at = datetime.now(timezone.utc)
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
            try:
                open_time = datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat()
                close_time = datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat()
                trade_count = int(row[8])
            except (OverflowError, OSError, TypeError, ValueError) as exc:
                raise ExchangeDataError("Binance returned invalid candle timestamp or trade-count metadata.") from exc
            if trade_count < 0:
                raise ExchangeDataError("Binance returned an invalid candle trade count.")
            previous_open = open_ms
            candles.append({
                "open_time": open_time,
                "close_time": close_time,
                "open": self._decimal(row[1], "open", positive=True),
                "high": self._decimal(row[2], "high", positive=True),
                "low": self._decimal(row[3], "low", positive=True),
                "close": self._decimal(row[4], "close", positive=True),
                "volume": self._decimal(row[5], "base volume"),
                "quote_volume": self._decimal(row[7], "quote volume"),
                "trade_count": trade_count,
                "taker_buy_base_volume": self._decimal(row[9], "taker buy base volume"),
                "taker_buy_quote_volume": self._decimal(row[10], "taker buy quote volume"),
                "is_closed": close_ms < int(received_at.timestamp() * 1000),
            })

        return {
            "exchange": self.exchange,
            "symbol": normalized,
            "timeframe": interval,
            "source": self.source,
            "source_url": url,
            "received_at": received_at.isoformat(),
            "timestamp_semantics": "open_time and close_time are candle boundaries in Unix milliseconds converted to UTC; they are not latest-trade event timestamps",
            "data_status": "timestamped_candles",
            "live_verified": False,
            "candles": candles,
            "fallback": None,
        }


    def get_top_usdt_symbols(self, limit: int = 10) -> dict:
        """Return a bounded set of high-volume Binance USDT spot pairs for research scanning."""
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 50:
            raise ValueError("limit must be an integer between 1 and 50")
        payload = self._get_json(f"{self.base_url}/api/v3/ticker/24hr")
        if not isinstance(payload, list):
            raise ExchangeDataError("Binance returned invalid 24-hour ticker data.")
        excluded_bases = {
            "USDC", "FDUSD", "BUSD", "TUSD", "USDP", "DAI", "USDE", "USDD",
            "UST", "USTC", "EUR", "TRY", "BRL", "BIDR", "AUD", "GBP",
        }
        leveraged_suffixes = ("UP", "DOWN", "BULL", "BEAR")
        ranked = []
        for row in payload:
            if not isinstance(row, dict):
                continue
            symbol = row.get("symbol")
            if not isinstance(symbol, str) or not symbol.endswith("USDT") or len(symbol) <= 4:
                continue
            base = symbol[:-4]
            if base in excluded_bases or base.endswith(leveraged_suffixes):
                continue
            try:
                quote_volume = float(row.get("quoteVolume"))
            except (TypeError, ValueError, OverflowError):
                continue
            if not math.isfinite(quote_volume) or quote_volume <= 0:
                continue
            ranked.append((quote_volume, symbol))
        ranked.sort(reverse=True)
        return {
            "symbols": [symbol for _, symbol in ranked[:limit]],
            "source": "Binance Spot 24h ticker",
            "source_url": f"{self.base_url}/api/v3/ticker/24hr",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "universe_scope": "Binance Spot USDT pairs ranked by 24h quote volume after stablecoin and leveraged-token exclusions.",
            "universe_count": len(ranked),
            "limit": limit,
        }


    def get_stablecoin_monitor(self) -> dict:
        """Return exchange-local stablecoin/USDT price deviations; this is not global supply or USD pricing."""
        payload = self._get_json(f"{self.base_url}/api/v3/ticker/24hr")
        if not isinstance(payload, list):
            raise ExchangeDataError("Binance returned invalid 24-hour ticker data for stablecoin monitoring.")
        stablecoin_bases = {"USDC", "FDUSD", "DAI", "TUSD", "USDP", "USDE", "USDD", "PYUSD", "BUSD"}
        received_at = datetime.now(timezone.utc)
        records = []
        for row in payload:
            if not isinstance(row, dict):
                continue
            symbol = row.get("symbol")
            if not isinstance(symbol, str) or not symbol.endswith("USDT"):
                continue
            base = symbol[:-4]
            if base not in stablecoin_bases:
                continue
            try:
                price = float(row.get("lastPrice"))
                quote_volume = float(row.get("quoteVolume"))
                close_time = int(row.get("closeTime"))
            except (TypeError, ValueError, OverflowError):
                continue
            if not math.isfinite(price) or price <= 0 or not math.isfinite(quote_volume) or quote_volume < 0:
                continue
            source_time = datetime.fromtimestamp(close_time / 1000, tz=timezone.utc)
            age = (received_at - source_time).total_seconds()
            recent = 0 <= age <= 30
            deviation_bps = (price - 1.0) * 10000
            absolute_deviation = abs(deviation_bps)
            status = "within_25bps" if absolute_deviation <= 25 else "watch_25_to_100bps" if absolute_deviation <= 100 else "large_deviation_over_100bps"
            records.append({
                "symbol": symbol, "base_asset": base, "quote_currency": "USDT",
                "last_price_usdt": price, "reference_price_usdt": 1.0,
                "peg_deviation_bps_vs_usdt": round(deviation_bps, 4),
                "status": status, "change_24h_pct": self._finite_number(row.get("priceChangePercent")),
                "quote_volume_24h_usdt": quote_volume,
                "high_24h_usdt": self._finite_number(row.get("highPrice")),
                "low_24h_usdt": self._finite_number(row.get("lowPrice")),
                "source_timestamp": source_time.isoformat(),
                "received_at": received_at.isoformat(),
                "data_status": "verified_recent_24h_ticker" if recent else "stale_24h_ticker",
                "live_verified": recent,
            })
        records.sort(key=lambda item: abs(item["peg_deviation_bps_vs_usdt"]), reverse=True)
        return {
            "exchange": "binance", "source": "Binance Spot 24h ticker",
            "source_url": f"{self.base_url}/api/v3/ticker/24hr",
            "quote_currency": "USDT", "reference_price": 1.0,
            "reference_semantics": "Deviation is measured against 1 USDT, not a direct USD oracle or global stablecoin peg.",
            "records": records, "record_count": len(records),
            "generated_at": received_at.isoformat(),
            "data_status": "available" if records else "no_stablecoin_usdt_pairs_available",
            "global_supply_included": False,
        }

    @staticmethod
    def _finite_number(value):
        try:
            parsed = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return parsed if math.isfinite(parsed) else None
