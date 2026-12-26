"""Read-only Binance USD-M Futures research data adapter.

Fetches public market-data endpoints only. It never accesses account data,
places orders, or requires an API key. Each endpoint has independent
availability/freshness metadata; the combined payload is never live-verified.
"""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
from copy import deepcopy
import math
import re
import statistics
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class BinanceFuturesResearchError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None,
                 retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class BinanceFuturesResearchAdapter:
    exchange = "binance_futures"
    source = "Binance USD-M Futures public REST API"
    base_url = "https://fapi.binance.com"
    cache_ttl_seconds = 60
    max_cache_entries = 128
    intervals_ms = {
        "15m": 15 * 60 * 1000,
        "1h": 60 * 60 * 1000,
        "4h": 4 * 60 * 60 * 1000,
        "6h": 6 * 60 * 60 * 1000,
        "1d": 24 * 60 * 60 * 1000,
    }
    max_age_ms = {
        "server_time": 15_000,
        "mark_funding": 30_000,
        "funding_history": 12 * 60 * 60 * 1000,
        "open_interest": 30_000,
        "open_interest_history": 3 * 60 * 60 * 1000,
        "taker_flow": 3 * 60 * 60 * 1000,
        "global_long_short": 3 * 60 * 60 * 1000,
        "order_book": 15_000,
    }

    def __init__(self, http_get=None, timeout_seconds: float = 8.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        self._request_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._cooldown_status = 429
        self._cache_lock = threading.Lock()
        self._cache: dict[tuple[str, str, int], tuple[float, dict]] = {}
        self._key_locks_guard = threading.Lock()
        self._key_locks: dict[tuple[str, str, int], threading.Lock] = {}

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "CryptoLiveDataNetwork/1.0",
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise BinanceFuturesResearchError(
                f"Binance USD-M Futures returned HTTP {exc.code}.",
                status_code=exc.code,
                retry_after=exc.headers.get("Retry-After"),
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise BinanceFuturesResearchError(
                "Unable to reach Binance USD-M Futures public market-data API."
            ) from exc

    def _get_json(self, path: str, params: dict | None = None):
        query = urlencode(params or {})
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        # Check the shared cooldown under lock, but do not hold the lock while
        # performing network I/O: the bounded scanner needs limited concurrency.
        with self._request_lock:
            remaining = self._cooldown_until - time.monotonic()
            cooldown_status = self._cooldown_status
        if remaining > 0:
            raise BinanceFuturesResearchError(
                "Binance Futures requests are paused by the shared Futures adapter cooldown.",
                status_code=cooldown_status,
                retry_after=str(max(1, int(remaining + 0.999))),
            )
        try:
            raw = self._http_get(url, self.timeout_seconds)
        except BinanceFuturesResearchError as exc:
            if exc.status_code in (403, 418, 429, 451) or (exc.status_code is not None and 500 <= exc.status_code < 600):
                default_delay = (
                    300 if exc.status_code in (403, 451)
                    else 5 if exc.status_code is not None and 500 <= exc.status_code < 600
                    else 60
                )
                try:
                    delay = max(1.0, min(86_400.0, float(exc.retry_after or default_delay)))
                except (TypeError, ValueError):
                    try:
                        retry_at = parsedate_to_datetime(exc.retry_after)
                        if retry_at.tzinfo is None:
                            retry_at = retry_at.replace(tzinfo=timezone.utc)
                        delay = max(1.0, min(86_400.0, (retry_at - datetime.now(timezone.utc)).total_seconds()))
                    except (TypeError, ValueError, OverflowError):
                        delay = float(default_delay)
                with self._request_lock:
                    self._cooldown_until = max(self._cooldown_until, time.monotonic() + delay)
                    self._cooldown_status = exc.status_code
                    remaining = max(1.0, self._cooldown_until - time.monotonic())
                raise BinanceFuturesResearchError(
                    str(exc), status_code=exc.status_code,
                    retry_after=str(max(1, int(remaining + 0.999))),
                ) from exc
            raise
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BinanceFuturesResearchError("Binance Futures returned malformed JSON.") from exc
        if not isinstance(payload, (dict, list)):
            raise BinanceFuturesResearchError("Binance Futures returned an unexpected response shape.")
        return payload, url

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        normalized = symbol.strip().upper() if isinstance(symbol, str) else ""
        if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized):
            raise ValueError("Use a valid USD-M Futures symbol such as BTCUSDT.")
        return normalized

    @staticmethod
    def _iso_from_ms(value):
        try:
            stamp = int(value)
            if stamp <= 0:
                return None
            return datetime.fromtimestamp(stamp / 1000, timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError, OSError):
            return None

    @staticmethod
    def _finite(value):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    @classmethod
    def _source_timestamp_ms(cls, name: str, payload):
        if name == "server_time":
            return payload.get("serverTime") if isinstance(payload, dict) else None
        if name in ("mark_funding", "open_interest"):
            return payload.get("time") if isinstance(payload, dict) else None
        if name == "funding_history":
            values = [row.get("fundingTime") for row in payload if isinstance(row, dict)]
        elif name in ("open_interest_history", "taker_flow", "global_long_short"):
            values = [row.get("timestamp") for row in payload if isinstance(row, dict)]
        elif name == "order_book":
            return payload.get("T", payload.get("E")) if isinstance(payload, dict) else None
        else:
            return None
        valid = [int(value) for value in values if str(value or "").isdigit()]
        return max(valid) if valid else None

    def _section(self, name: str, path: str, params: dict | None = None,
                 expected_type=None, max_age_ms: int | None = None) -> dict:
        try:
            payload, url = self._get_json(path, params)
            if expected_type and not isinstance(payload, expected_type):
                raise BinanceFuturesResearchError(f"Binance returned an invalid {name} response shape.")
            # Receipt time must be captured after the upstream response arrives.
            received = datetime.now(timezone.utc)
            stamp_ms = self._source_timestamp_ms(name, payload)
            age_ms = int((received.timestamp() * 1000) - int(stamp_ms)) if stamp_ms is not None else None
            freshness = {
                "source_timestamp": self._iso_from_ms(stamp_ms),
                "received_at": received.isoformat(),
                "age_ms": age_ms,
                "max_age_ms": max_age_ms,
                "status": (
                    "fresh" if age_ms is not None and -5_000 <= age_ms <= max_age_ms
                    else "stale" if age_ms is not None
                    else "timestamp_unavailable"
                ),
            }
            return {
                "status": "available" if freshness["status"] == "fresh" else freshness["status"],
                "source": self.source, "source_url": url,
                "source_timestamp": freshness["source_timestamp"],
                "received_at": freshness["received_at"],
                "freshness": freshness, "data": payload, "error": None,
            }
        except BinanceFuturesResearchError as exc:
            query = urlencode(params or {})
            request_url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
            return {
                "status": "unavailable", "source": self.source,
                "source_url": request_url,
                "source_timestamp": None, "received_at": datetime.now(timezone.utc).isoformat(),
                "freshness": {"status": "unavailable", "age_ms": None, "max_age_ms": max_age_ms},
                "data": None,
                "error": {
                    "message": str(exc), "upstream_status": exc.status_code,
                    "retry_after": exc.retry_after,
                },
            }

    @staticmethod
    def _refresh_cached_report(report: dict, now: datetime | None = None) -> dict:
        """Recompute source freshness at cache-read time without mutating cached data."""
        refreshed = deepcopy(report)
        now = now or datetime.now(timezone.utc)
        sections = refreshed.get("sections", {})
        for section in sections.values():
            if section.get("status") not in {"available", "stale"}:
                continue
            freshness = section.setdefault("freshness", {})
            source_timestamp = section.get("source_timestamp")
            max_age_ms = freshness.get("max_age_ms")
            if not source_timestamp or max_age_ms is None:
                section["status"] = "timestamp_unavailable"
                freshness["status"] = "timestamp_unavailable"
                freshness["age_ms"] = None
                continue
            try:
                stamp = datetime.fromisoformat(source_timestamp.replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                age_ms = int((now - stamp).total_seconds() * 1000)
            except (TypeError, ValueError, OverflowError):
                section["status"] = "timestamp_unavailable"
                freshness["status"] = "timestamp_unavailable"
                freshness["age_ms"] = None
                continue
            freshness["age_ms"] = age_ms
            freshness["status"] = "fresh" if -5_000 <= age_ms <= max_age_ms else "stale"
            section["status"] = "available" if freshness["status"] == "fresh" else "stale"
        available = sum(section.get("status") == "available" for section in sections.values())
        stale = sum(section.get("status") == "stale" for section in sections.values())
        unavailable = sum(section.get("status") not in {"available", "stale"} for section in sections.values())
        refreshed["coverage"] = {
            "available": available, "stale": stale,
            "unavailable": unavailable, "total": len(sections),
        }
        refreshed["research_status"] = (
            "complete" if unavailable == 0 and stale == 0
            else "partial" if available or stale else "unavailable"
        )
        return refreshed

    def _closed_candles(self, raw_rows, server_time_ms: int | None, interval: str,
                        received_at: str, *, finality_reference: str | None = None) -> dict:
        if server_time_ms is None:
            return {
                "status": "unavailable", "source": self.source,
                "source_url": f"{self.base_url}/fapi/v1/klines",
                "source_timestamp": None, "received_at": received_at,
                "finality_reference": None,
                "freshness": {"status": "unavailable", "reason": "No fresh Binance exchange timestamp is available; candle completion cannot be verified."},
                "data": None, "error": {"message": "Cannot classify candles as closed without a fresh Binance exchange timestamp."},
            }
        if not isinstance(raw_rows, list):
            raise BinanceFuturesResearchError("Binance returned an invalid Futures kline list.")
        candles = []
        for row in raw_rows:
            if not isinstance(row, list) or len(row) < 12:
                continue
            try:
                open_ms, close_ms = int(row[0]), int(row[6])
                values = [self._finite(row[index]) for index in (1, 2, 3, 4, 5)]
                if any(value is None for value in values):
                    continue
                open_price, high, low, close, volume = values
                if min(open_price, high, low, close) <= 0 or volume < 0:
                    continue
                if close_ms >= server_time_ms:
                    continue
                if high < max(open_price, close, low) or low > min(open_price, close, high):
                    continue
            except (TypeError, ValueError, IndexError):
                continue
            candles.append({
                "open_time": self._iso_from_ms(open_ms),
                "open_time_ms": open_ms,
                "open": str(row[1]), "high": str(row[2]), "low": str(row[3]),
                "close": str(row[4]), "volume": str(row[5]),
                "close_time": self._iso_from_ms(close_ms),
                "close_time_ms": close_ms,
                "quote_volume": str(row[7]), "trade_count": row[8],
                "taker_buy_base_volume": str(row[9]),
                "taker_buy_quote_volume": str(row[10]),
            })
        candles.sort(key=lambda item: item["open_time_ms"])
        latest_close_ms = candles[-1]["close_time_ms"] if candles else None
        received = datetime.fromisoformat(received_at)
        age_ms = int(received.timestamp() * 1000 - latest_close_ms) if latest_close_ms else None
        max_age = self.intervals_ms[interval] * 2
        status = "fresh" if age_ms is not None and -5_000 <= age_ms <= max_age else "stale" if age_ms is not None else "unavailable"
        return {
            "status": "available" if status == "fresh" else status,
            "source": self.source,
            "source_url": f"{self.base_url}/fapi/v1/klines",
            "source_timestamp": self._iso_from_ms(latest_close_ms),
            "received_at": received_at,
            "finality_reference": finality_reference,
            "freshness": {"status": status, "age_ms": age_ms, "max_age_ms": max_age},
            "data": candles, "closed_candle_count": len(candles),
            "error": None if candles else {"message": "No valid completed candles were returned."},
        }

    def _derive_features(self, sections: dict) -> dict:
        features = {}
        mark = sections.get("mark_funding", {}).get("data")
        if isinstance(mark, dict):
            mark_price = self._finite(mark.get("markPrice"))
            index_price = self._finite(mark.get("indexPrice"))
            if mark_price is not None and index_price is not None and index_price > 0:
                features["mark_index_basis_pct"] = (mark_price / index_price - 1) * 100
            funding = self._finite(mark.get("lastFundingRate"))
            if funding is not None:
                features["latest_funding_rate"] = funding
                features["next_funding_time"] = self._iso_from_ms(mark.get("nextFundingTime"))

        funding_rows = sections.get("funding_history", {}).get("data")
        if isinstance(funding_rows, list):
            rates = [self._finite(row.get("fundingRate")) for row in funding_rows if isinstance(row, dict)]
            rates = [value for value in rates if value is not None]
            if len(rates) >= 2:
                mean = statistics.fmean(rates)
                deviation = statistics.pstdev(rates)
                latest = rates[-1]
                features["funding_history_mean"] = mean
                features["funding_history_observations"] = len(rates)
                features["funding_zscore"] = (latest - mean) / deviation if deviation > 0 else None

        oi_rows = sections.get("open_interest_history", {}).get("data")
        if isinstance(oi_rows, list) and len(oi_rows) >= 2:
            ordered = sorted(oi_rows, key=lambda row: int(row.get("timestamp", 0)) if isinstance(row, dict) else 0)
            first = self._finite(ordered[0].get("sumOpenInterestValue"))
            last = self._finite(ordered[-1].get("sumOpenInterestValue"))
            if first is not None and last is not None and first > 0:
                features["open_interest_value_change_pct"] = (last / first - 1) * 100

        taker_rows = sections.get("taker_flow", {}).get("data")
        if isinstance(taker_rows, list) and taker_rows:
            latest = max((row for row in taker_rows if isinstance(row, dict)),
                         key=lambda row: int(row.get("timestamp", 0)), default=None)
            if latest:
                buy, sell = self._finite(latest.get("buyVol")), self._finite(latest.get("sellVol"))
                if buy is not None and sell is not None and buy + sell > 0:
                    features["taker_flow_imbalance"] = (buy - sell) / (buy + sell)
                    features["taker_buy_sell_ratio"] = buy / sell if sell > 0 else None

        long_rows = sections.get("global_long_short", {}).get("data")
        if isinstance(long_rows, list) and long_rows:
            latest = max((row for row in long_rows if isinstance(row, dict)),
                         key=lambda row: int(row.get("timestamp", 0)), default=None)
            if latest:
                for field in ("longShortRatio", "longAccount", "shortAccount"):
                    value = self._finite(latest.get(field))
                    if value is not None:
                        features["global_" + field[0].lower() + field[1:]] = value

        book = sections.get("order_book", {}).get("data")
        if isinstance(book, dict):
            bids, asks = book.get("bids") or [], book.get("asks") or []
            if bids and asks:
                bid, ask = self._finite(bids[0][0]), self._finite(asks[0][0])
                if bid is not None and ask is not None and bid > 0 and ask >= bid:
                    mid = (bid + ask) / 2
                    features["spread_bps"] = (ask - bid) / mid * 10_000
            bid_depth = sum(self._finite(row[1]) or 0 for row in bids if isinstance(row, list) and len(row) > 1)
            ask_depth = sum(self._finite(row[1]) or 0 for row in asks if isinstance(row, list) and len(row) > 1)
            if bid_depth + ask_depth > 0:
                features["top_depth_imbalance"] = (bid_depth - ask_depth) / (bid_depth + ask_depth)

        candles = sections.get("candles", {}).get("data")
        if isinstance(candles, list) and len(candles) >= 3:
            closes = [self._finite(row.get("close")) for row in candles]
            closes = [value for value in closes if value is not None and value > 0]
            returns = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
            if len(returns) >= 2:
                features["realized_volatility_pct_per_candle"] = statistics.pstdev(returns) * 100
                features["return_observations"] = len(returns)
        return features

    def _lock_for_key(self, cache_key: tuple[str, str, int]) -> threading.Lock:
        with self._key_locks_guard:
            lock = self._key_locks.get(cache_key)
            if lock is None:
                if len(self._key_locks) >= self.max_cache_entries:
                    for old_key, old_lock in list(self._key_locks.items()):
                        if not old_lock.locked():
                            self._key_locks.pop(old_key, None)
                            break
                lock = threading.Lock()
                self._key_locks[cache_key] = lock
            return lock

    def get_research(self, symbol: str, interval: str = "1h", limit: int = 100) -> dict:
        normalized = self._validate_symbol(symbol)
        if interval not in self.intervals_ms:
            raise ValueError("interval must be one of 15m, 1h, 4h, 6h, or 1d")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 30 <= limit <= 500:
            raise ValueError("limit must be between 30 and 500")
        cache_key = (normalized, interval, limit)
        with self._lock_for_key(cache_key):
            cache_key = (normalized, interval, limit)
            now = time.monotonic()
            with self._cache_lock:
                cached = self._cache.get(cache_key)
                if cached and now - cached[0] < self.cache_ttl_seconds:
                    refreshed = self._refresh_cached_report(cached[1])
                    return {**refreshed, "cache_status": "cached",
                            "cache_age_seconds": round(now - cached[0], 2)}

            period = interval
            sections = {}
            sections["server_time"] = self._section(
                "server_time", "/fapi/v1/time", expected_type=dict,
                max_age_ms=self.max_age_ms["server_time"])
            sections["mark_funding"] = self._section(
                "mark_funding", "/fapi/v1/premiumIndex", {"symbol": normalized},
                expected_type=dict, max_age_ms=self.max_age_ms["mark_funding"])
            sections["funding_history"] = self._section(
                "funding_history", "/fapi/v1/fundingRate", {"symbol": normalized, "limit": 30},
                expected_type=list, max_age_ms=self.max_age_ms["funding_history"])
            sections["open_interest"] = self._section(
                "open_interest", "/fapi/v1/openInterest", {"symbol": normalized},
                expected_type=dict, max_age_ms=self.max_age_ms["open_interest"])
            sections["open_interest_history"] = self._section(
                "open_interest_history", "/futures/data/openInterestHist",
                {"symbol": normalized, "period": period, "limit": 30},
                expected_type=list, max_age_ms=self.intervals_ms[interval] * 3)
            sections["taker_flow"] = self._section(
                "taker_flow", "/futures/data/takerlongshortRatio",
                {"symbol": normalized, "period": period, "limit": 30},
                expected_type=list, max_age_ms=self.intervals_ms[interval] * 3)
            sections["global_long_short"] = self._section(
                "global_long_short", "/futures/data/globalLongShortAccountRatio",
                {"symbol": normalized, "period": period, "limit": 30},
                expected_type=list, max_age_ms=self.intervals_ms[interval] * 3)
            sections["order_book"] = self._section(
                "order_book", "/fapi/v1/depth", {"symbol": normalized, "limit": 20},
                expected_type=dict, max_age_ms=self.max_age_ms["order_book"])

            server_time = sections["server_time"].get("data")
            server_time_ms = (
                self._source_timestamp_ms("server_time", server_time)
                if sections["server_time"].get("status") == "available" and isinstance(server_time, dict)
                else None
            )
            finality_reference = "binance_server_time" if server_time_ms is not None else None
            if server_time_ms is None and sections["mark_funding"].get("status") == "available":
                mark = sections["mark_funding"].get("data")
                mark_time_ms = self._source_timestamp_ms("mark_funding", mark) if isinstance(mark, dict) else None
                if mark_time_ms is not None:
                    server_time_ms = mark_time_ms
                    finality_reference = "mark_funding_time_fallback"
            candle_params = {"symbol": normalized, "interval": interval, "limit": limit}
            candle_query = urlencode(candle_params)
            candle_request_url = f"{self.base_url}/fapi/v1/klines?{candle_query}"
            try:
                candles_payload, candles_url = self._get_json("/fapi/v1/klines", candle_params)
                candles_received_at = datetime.now(timezone.utc).isoformat()
                candles = self._closed_candles(
                    candles_payload, server_time_ms, interval, candles_received_at,
                    finality_reference=finality_reference)
                candles["source_url"] = candles_url
                sections["candles"] = candles
            except BinanceFuturesResearchError as exc:
                candles_received_at = datetime.now(timezone.utc).isoformat()
                sections["candles"] = {
                    "status": "unavailable", "source": self.source,
                    "source_url": candle_request_url,
                    "source_timestamp": None, "received_at": candles_received_at,
                    "freshness": {"status": "unavailable", "age_ms": None},
                    "data": None, "error": {"message": str(exc), "upstream_status": exc.status_code,
                                            "retry_after": exc.retry_after},
                }

            received_at = datetime.now(timezone.utc).isoformat()
            available = sum(section.get("status") == "available" for section in sections.values())
            stale = sum(section.get("status") == "stale" for section in sections.values())
            unavailable = sum(section.get("status") not in {"available", "stale"} for section in sections.values())
            result = {
                "schema_version": "1.0",
                "research_type": "binance_usdm_futures_market_research",
                "exchange": self.exchange, "symbol": normalized,
                "contract_type": "USD-M perpetual market data",
                "interval": interval, "requested_candles": limit,
                "source": self.source, "source_url": self.base_url,
                "generated_at": received_at, "received_at": received_at,
                "sections": sections,
                "derived_features": self._derive_features(sections),
                "coverage": {"available": available, "stale": stale,
                             "unavailable": unavailable, "total": len(sections)},
                "research_status": "complete" if unavailable == 0 and stale == 0 else "partial" if available or stale else "unavailable",
                "live_verified": False,
                "trading_enabled": False,
                "limitations": [
                    "Read-only public market data only; no account endpoints, API keys or order functions are used.",
                    "Mark/index prices and aggregated statistics are not the same as a latest trade event.",
                    "Completed klines use Binance server time; if unavailable, a fresh premiumIndex exchange timestamp may be used as an explicitly labelled fallback. If neither timestamp is fresh, candle completion is not inferred.",
                    "Top-trader account/position ratio endpoints are omitted because the current Binance documentation requires an API key.",
                    "Liquidation-event streams and historical liquidation archives are not included in this REST snapshot.",
                    "Derived values are descriptive features, not alpha signals, risk limits or trading instructions.",
                ],
                "cache_status": "fresh", "cache_age_seconds": 0,
            }
            with self._cache_lock:
                if cache_key not in self._cache and len(self._cache) >= self.max_cache_entries:
                    oldest_key = min(self._cache, key=lambda key: self._cache[key][0])
                    self._cache.pop(oldest_key, None)
                self._cache[cache_key] = (time.monotonic(), result)
            return result

    def get_scanner_enrichment(self, symbols: list[str], interval: str = "1h", max_symbols: int = 10) -> dict:
        """Fetch bounded, descriptive Futures enrichment for a small scanner shortlist.

        Three public endpoints per symbol: mark/funding, current open interest,
        and taker buy/sell volume. This is deliberately not a whole-market sweep.
        """
        if interval not in ("15m", "1h", "4h"):
            raise ValueError("interval must be one of 15m, 1h, or 4h")
        if isinstance(max_symbols, bool) or not isinstance(max_symbols, int) or not 1 <= max_symbols <= 10:
            raise ValueError("max_symbols must be between 1 and 10")
        if not isinstance(symbols, list) or len(symbols) > max_symbols:
            raise ValueError("symbols must be a list no longer than max_symbols")
        normalized = []
        for symbol in symbols:
            value = self._validate_symbol(symbol)
            if value not in normalized:
                normalized.append(value)
        results = {}
        for symbol in normalized:
            sections = {
                "mark_funding": self._section(
                    "mark_funding", "/fapi/v1/premiumIndex", {"symbol": symbol},
                    expected_type=dict, max_age_ms=self.max_age_ms["mark_funding"]),
                "open_interest": self._section(
                    "open_interest", "/fapi/v1/openInterest", {"symbol": symbol},
                    expected_type=dict, max_age_ms=self.max_age_ms["open_interest"]),
                "taker_flow": self._section(
                    "taker_flow", "/futures/data/takerlongshortRatio",
                    {"symbol": symbol, "period": interval, "limit": 1},
                    expected_type=list, max_age_ms=self.intervals_ms[interval] * 3),
            }
            features = self._derive_features(sections)
            available = sum(item["status"] == "available" for item in sections.values())
            stale = sum(item["status"] == "stale" for item in sections.values())
            results[symbol] = {
                "status": "complete" if available == 3 else "partial" if available or stale else "unavailable",
                "sections": sections,
                "features": features,
                "coverage": {"available": available, "stale": stale, "unavailable": 3 - available - stale, "total": 3},
                "interpretation": "Descriptive market context only; these metrics do not independently create or upgrade a BUY/SELL signal.",
            }
        return {
            "schema_version": "1.0",
            "source": self.source,
            "interval": interval,
            "symbol_count": len(results),
            "request_count_max": len(results) * 3,
            "results": results,
            "live_verified": False,
            "trading_enabled": False,
        }

