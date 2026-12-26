"""Bounded, evidence-gated Binance USD-M Futures whole-market scanner.

Only public exchange metadata, 24h tickers and completed klines are used.
No account endpoints, order endpoints, provider rotation or trade execution.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
import math
import threading
import time

from app.analysis.indicators import analyze_candles
from app.exchanges.binance_futures_research import BinanceFuturesResearchError

TIMEFRAMES = ("15m", "1h", "4h")
INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}
DEFAULT_LIMIT = 50
MAX_LIMIT = 100
CANDLE_LIMIT = 200
MAX_WORKERS = 3
CACHE_TTL_SECONDS = 60
MAX_SCAN_SECONDS = 90
RESTRICTED_STATUSES = {403, 418, 429, 451}


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _iso(ms):
    try:
        return datetime.fromtimestamp(int(ms) / 1000, timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _utc_now():
    return datetime.now(timezone.utc)


class BinanceFuturesSignalScanner:
    """Synchronous scanner with bounded concurrency and a process-local cache."""

    def __init__(self, adapter, *, clock=None, max_workers=MAX_WORKERS):
        if not 1 <= int(max_workers) <= MAX_WORKERS:
            raise ValueError(f"max_workers must be between 1 and {MAX_WORKERS}")
        self.adapter = adapter
        self.clock = clock or _utc_now
        self.max_workers = int(max_workers)
        self._lock = threading.Lock()
        self._cache = None
        self._cached_at = 0.0
        self._cache_limit = None
        self._last_successful_scan_at = None

    def _get(self, path, params=None):
        # The shared adapter owns the process-local cooldown and preserves the
        # upstream HTTP status/Retry-After for every request after a restriction.
        return self.adapter._get_json(path, params)

    @staticmethod
    def _discover(markets, tickers, *, server_time_ms=None):
        if not isinstance(markets, dict) or not isinstance(markets.get("symbols"), list):
            raise ValueError("Binance exchangeInfo response is malformed.")
        if not isinstance(tickers, list):
            raise ValueError("Binance 24h ticker response is malformed.")
        market_rows = {}
        seen_markets, duplicates = set(), set()
        for row in markets["symbols"]:
            if not isinstance(row, dict):
                continue
            raw_symbol = row.get("symbol")
            if not isinstance(raw_symbol, str) or not raw_symbol.strip():
                continue
            symbol = raw_symbol.strip().upper()
            if symbol in seen_markets:
                market_rows.pop(symbol, None)
                duplicates.add(symbol)
                continue
            seen_markets.add(symbol)
            base = row.get("baseAsset")
            if not isinstance(base, str) or not base.strip() or not base.strip().isalnum():
                continue
            base = base.strip().upper()
            if symbol != base + "USDT":
                continue
            if row.get("contractType") != "PERPETUAL" or row.get("quoteAsset") != "USDT" or row.get("status") != "TRADING":
                continue
            market_rows[symbol] = row

        ticker_rows, seen_tickers, duplicate_tickers = {}, set(), set()
        for row in tickers:
            if not isinstance(row, dict):
                continue
            raw_symbol = row.get("symbol")
            if not isinstance(raw_symbol, str) or not raw_symbol.strip():
                continue
            symbol = raw_symbol.strip().upper()
            if symbol in seen_tickers:
                ticker_rows.pop(symbol, None)
                duplicate_tickers.add(symbol)
                continue
            seen_tickers.add(symbol)
            volume = _number(row.get("quoteVolume"))
            if volume is None or volume < 0:
                continue
            if server_time_ms is not None:
                close_time = row.get("closeTime")
                if isinstance(close_time, bool) or not isinstance(close_time, (int, float)):
                    continue
                age = server_time_ms - int(close_time)
                if age < -5_000 or age > 120_000:
                    continue
            ticker_rows[symbol] = {**row, "_quote_volume": volume}

        eligible = []
        for symbol, market in market_rows.items():
            ticker = ticker_rows.get(symbol)
            if ticker is None or symbol in duplicate_tickers:
                continue
            price = _number(ticker.get("lastPrice"))
            if price is None or price <= 0:
                continue
            eligible.append({
                "symbol": symbol,
                "base_asset": market["baseAsset"],
                "quote_asset": "USDT",
                "quote_volume_24h": ticker["_quote_volume"],
                "last_price": price,
                "ticker_close_time": ticker.get("closeTime"),
            })
        eligible.sort(key=lambda item: (-item["quote_volume_24h"], item["symbol"]))
        return eligible, len(duplicates), len(duplicate_tickers)

    @staticmethod
    def _validate_candles(rows, *, symbol, timeframe, server_time_ms, received_at):
        interval = INTERVAL_MS[timeframe]
        if not isinstance(rows, list):
            raise ValueError("Kline response must be a list.")
        candles = []
        seen = set()
        previous_open = None
        for row in rows:
            if not isinstance(row, list) or len(row) < 12:
                raise ValueError("Malformed kline row.")
            try:
                opened, closed = int(row[0]), int(row[6])
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Invalid kline timestamps.")
            if opened in seen:
                raise ValueError("Duplicate candle timestamp.")
            if previous_open is not None and opened < previous_open:
                raise ValueError("Candle timestamps are out of order.")
            previous_open = opened
            seen.add(opened)
            if opened % interval != 0 or closed != opened + interval - 1:
                raise ValueError("Candle interval boundaries are misaligned.")
            if closed >= server_time_ms:
                continue
            values = [_number(row[i]) for i in (1, 2, 3, 4, 5)]
            if any(value is None for value in values):
                raise ValueError("Candle contains malformed OHLCV.")
            op, high, low, close, volume = values
            if min(op, high, low, close) <= 0 or volume < 0 or high < max(op, close, low) or low > min(op, close, high):
                raise ValueError("Candle OHLCV integrity check failed.")
            candles.append({
                "open": op, "high": high, "low": low, "close": close,
                "volume": volume, "open_time_ms": opened, "close_time_ms": closed,
                "open_time": _iso(opened), "close_time": _iso(closed), "is_closed": True,
            })
        candles.sort(key=lambda item: item["open_time_ms"])
        if len(candles) < CANDLE_LIMIT:
            raise ValueError(f"Insufficient completed history: {len(candles)}/{CANDLE_LIMIT} candles.")
        for previous, current in zip(candles, candles[1:]):
            if current["open_time_ms"] - previous["open_time_ms"] != interval:
                raise ValueError("Candle sequence contains a gap or overlap.")
        age_ms = int(received_at.timestamp() * 1000) - candles[-1]["close_time_ms"]
        if age_ms < -5000 or age_ms > interval * 2:
            raise ValueError(f"Latest completed candle is stale or future-dated ({age_ms} ms).")
        return candles, age_ms

    @staticmethod
    def _timeframe_analysis(candles):
        metrics = analyze_candles(candles)
        closes = [item["close"] for item in candles]
        volumes = [item["volume"] for item in candles]
        prior = volumes[-21:-1]
        avg_volume = sum(prior) / len(prior) if prior else 0
        relative_volume = volumes[-1] / avg_volume if avg_volume > 0 else None
        ema20, ema50 = metrics["ema_20"], metrics["ema_50"]
        bullish = closes[-1] > ema20 > ema50
        bearish = closes[-1] < ema20 < ema50
        macd_bull = metrics["macd_histogram"] > 0
        macd_bear = metrics["macd_histogram"] < 0
        rsi = metrics["rsi_14"]
        trend_direction = "bullish" if bullish else "bearish" if bearish else "neutral"
        momentum_direction = "bullish" if macd_bull and 50 <= rsi < 75 else "bearish" if macd_bear and 25 < rsi <= 50 else "neutral"
        direction = trend_direction if trend_direction == momentum_direction else "neutral"
        conflicts = []
        if trend_direction != momentum_direction:
            conflicts.append("EMA trend and MACD/RSI momentum disagree.")
        if relative_volume is None or relative_volume < 0.8:
            conflicts.append("Relative volume is below the 0.8x minimum.")
        if metrics["breakout"] == "bullish" and trend_direction == "bearish":
            conflicts.append("Bullish range breakout conflicts with bearish EMA trend.")
        if metrics["breakout"] == "bearish" and trend_direction == "bullish":
            conflicts.append("Bearish range breakout conflicts with bullish EMA trend.")
        return {
            "direction": direction, "trend_direction": trend_direction,
            "momentum_direction": momentum_direction, "conflicting_indicators": conflicts,
            "close": closes[-1], "rsi_14": rsi,
            "macd": metrics["macd"], "macd_signal": metrics["macd_signal"],
            "macd_histogram": metrics["macd_histogram"],
            "ema_20": ema20, "ema_50": ema50,
            "relative_volume": relative_volume,
            "atr_14": metrics["atr_14"], "breakout": metrics["breakout"],
            "market_structure": metrics["market_structure"],
            "support_levels": metrics["support_levels"],
            "resistance_levels": metrics["resistance_levels"],
            "momentum_pct": metrics["momentum_pct"],
            "realized_volatility_pct_per_candle": metrics["realized_volatility_pct_per_candle"],
            "source_timestamp": _iso(candles[-1]["close_time_ms"]),
            "candle_count": len(candles),
            "window_start_timestamp": candles[0]["open_time"],
            "window_end_timestamp": candles[-1]["close_time"],
            "period_return_pct": round((closes[-1] / closes[0] - 1) * 100, 6) if closes[0] > 0 else None,
        }

    @staticmethod
    def _signal(timeframes):
        analyses = [timeframes.get(frame, {}).get("analysis", {}) for frame in TIMEFRAMES]
        directions = [item.get("direction") for item in analyses]
        valid = all(direction in {"bullish", "bearish", "neutral"} for direction in directions)
        components = {}
        if not valid:
            provider_failure = any(
                row.get("failure_type") == "provider" or row.get("upstream_status") is not None
                for row in timeframes.values() if isinstance(row, dict)
            )
            return {
                "direction": "UNAVAILABLE" if provider_failure else "INSUFFICIENT_DATA",
                "score": None, "components": {},
                "reason": "Provider data is unavailable." if provider_failure else "One or more required timeframes failed candle validation.",
            }
        bullish_count, bearish_count = directions.count("bullish"), directions.count("bearish")
        chosen = "bullish" if bullish_count == 3 else "bearish" if bearish_count == 3 else None
        if chosen:
            trend_alignment = sum(item.get("trend_direction") == chosen for item in analyses) / 3 * 40
            momentum_alignment = sum(item.get("momentum_direction") == chosen for item in analyses) / 3 * 30
            volume_support = sum(min(1.0, (item.get("relative_volume") or 0) / 1.5) for item in analyses) / 3 * 30
            components = {
                "trend_alignment": round(trend_alignment, 2),
                "momentum_alignment": round(momentum_alignment, 2),
                "relative_volume_support": round(volume_support, 2),
            }
            chosen_score = round(sum(components.values()), 2)
        else:
            components = {"trend_alignment": 0, "momentum_alignment": 0, "relative_volume_support": round(sum(min(1.0, (item.get("relative_volume") or 0) / 1.5) for item in analyses) / 3 * 30, 2)}
            chosen_score = 0
        volume_ok = all(
            (timeframes[frame]["analysis"].get("relative_volume") or 0) >= 0.8
            for frame in TIMEFRAMES
        )
        breakout_conflict = any(
            any("breakout conflicts" in str(conflict) for conflict in item.get("conflicting_indicators", []))
            for item in analyses
        )
        if chosen and chosen_score >= 90 and volume_ok and not breakout_conflict:
            return {
                "direction": "BUY" if chosen == "bullish" else "SELL",
                "score": chosen_score, "components": components,
                "reason": "All three completed timeframes agree, EMA trend and MACD/RSI momentum align, and relative volume clears the minimum.",
            }
        return {
            "direction": "WAIT", "score": max(components.values()) if components else 0,
            "components": components,
            "reason": "The 15m/1h/4h alignment, minimum aggregate evidence score (90), relative-volume floor or breakout consistency gate is not satisfied.",
        }

    @staticmethod
    def _add_btc_relative_strength(results):
        """Attach matched-window excess return vs BTC without extra provider requests."""
        benchmark = next((row for row in results if row.get("symbol") == "BTCUSDT"), None)
        for row in results:
            timeframe_values = {}
            for frame in TIMEFRAMES:
                item = row.get("timeframes", {}).get(frame, {})
                analysis = item.get("analysis", {}) if isinstance(item, dict) else {}
                benchmark_item = benchmark.get("timeframes", {}).get(frame, {}) if benchmark else {}
                benchmark_analysis = benchmark_item.get("analysis", {}) if isinstance(benchmark_item, dict) else {}
                value = None
                status = "unavailable"
                reason = "BTC benchmark candles were not included in this scan."
                if row.get("symbol") == "BTCUSDT" and item.get("status") == "complete":
                    value, status, reason = 0.0, "benchmark", None
                elif item.get("status") == "complete" and benchmark_item.get("status") == "complete":
                    aligned = (
                        analysis.get("window_start_timestamp") == benchmark_analysis.get("window_start_timestamp")
                        and analysis.get("window_end_timestamp") == benchmark_analysis.get("window_end_timestamp")
                        and analysis.get("candle_count") == benchmark_analysis.get("candle_count")
                    )
                    asset_return = _number(analysis.get("period_return_pct"))
                    btc_return = _number(benchmark_analysis.get("period_return_pct"))
                    if aligned and asset_return is not None and btc_return is not None:
                        value = round(asset_return - btc_return, 4)
                        status, reason = "available", None
                    else:
                        reason = "Asset and BTC candle windows do not match exactly."
                analysis["relative_strength_vs_btc_pct"] = value
                analysis["relative_strength_status"] = status
                analysis["relative_strength_reason"] = reason
                timeframe_values[frame] = value
            available = [value for value in timeframe_values.values() if value is not None]
            row["relative_strength_vs_btc"] = {
                "benchmark_symbol": "BTCUSDT",
                "status": "available" if len(available) == len(TIMEFRAMES) else "partial" if available else "unavailable",
                "average_excess_return_pct": round(sum(available) / len(available), 4) if available else None,
                "timeframes": timeframe_values,
                "interpretation": "Percentage-point excess return over BTC across matched completed-candle windows; informational only, not a signal gate.",
            }

    def scan(self, limit=DEFAULT_LIMIT, *, force=False):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
        with self._lock:
            now_mono = time.monotonic()
            if not force and self._cache is not None and self._cache_limit == limit and now_mono - self._cached_at < CACHE_TTL_SECONDS:
                cached = deepcopy(self._cache)
                cached["cache_status"] = "cached"
                cached["cache_age_seconds"] = round(now_mono - self._cached_at, 2)
                return cached
            started = self.clock()
            scan_id = started.strftime("%Y%m%dT%H%M%S%fZ")
            try:
                server, _ = self._get("/fapi/v1/time")
                server_time_ms = int(server["serverTime"])
                server_received = self.clock()
                if abs(int(server_received.timestamp() * 1000) - server_time_ms) > 30_000:
                    raise ValueError("Binance server-time sample is stale or outside allowed clock skew.")
                market_info, _ = self._get("/fapi/v1/exchangeInfo")
                tickers, ticker_url = self._get("/fapi/v1/ticker/24hr")
                eligible, duplicate_markets, duplicate_tickers = self._discover(market_info, tickers, server_time_ms=server_time_ms)
            except Exception as exc:
                finished = self.clock()
                status = getattr(exc, "status_code", None)
                result = {
                    "schema_version": "1.0", "scan_id": scan_id,
                    "status": "unavailable", "started_at": started.isoformat(),
                    "completed_at": finished.isoformat(), "source": self.adapter.source,
                    "requested_symbol_count": limit, "eligible_symbol_count": 0,
                    "scanned_symbol_count": 0, "failed_symbol_count": 0,
                    "coverage_pct": 0.0, "results": [],
                    "last_successful_scan_at": self._last_successful_scan_at,
                    "provider_restriction": {
                        "active": status in RESTRICTED_STATUSES, "http_status": status,
                        "retry_after": getattr(exc, "retry_after", None),
                    },
                    "error": str(exc), "cache_status": "not_cached",
                }
                return result

            selected = eligible[:limit]
            for candidate in selected:
                candidate["ticker_source_url"] = ticker_url
            results, failures = [], []
            restricted = None
            # Only three concurrent kline requests are ever in flight. Each symbol
            # is analysed only after all required intervals have been retrieved.
            for offset in range(0, len(selected), 1):
                if restricted:
                    break
                if time.monotonic() - now_mono >= MAX_SCAN_SECONDS:
                    failures.append({"error": "Scan time budget exhausted; remaining symbols were not requested."})
                    break
                candidate = selected[offset]
                try:
                    with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                        futures = {
                            pool.submit(self._fetch_one_timeframe, candidate["symbol"], frame, server_time_ms): frame
                            for frame in TIMEFRAMES
                        }
                        tf_rows = {}
                        for future in as_completed(futures):
                            frame = futures[future]
                            try:
                                tf_rows[frame] = future.result()
                            except Exception as exc:
                                status = getattr(exc, "status_code", None)
                                tf_rows[frame] = {
                                    "status": "unavailable", "error": str(exc),
                                    "upstream_status": status,
                                    "retry_after": getattr(exc, "retry_after", None),
                                    "failure_type": "provider" if isinstance(exc, BinanceFuturesResearchError) else "validation",
                                }
                                if status in RESTRICTED_STATUSES:
                                    restricted = {"active": True, "http_status": status, "message": "Scanning stopped; Binance restriction is honored without provider rotation."}
                    if restricted:
                        row = self._assemble_from_timeframes(candidate, tf_rows)
                        results.append(row)
                        break
                    results.append(self._assemble_from_timeframes(candidate, tf_rows))
                except Exception as exc:
                    failures.append({"symbol": candidate["symbol"], "error": str(exc)})
            self._add_btc_relative_strength(results)
            scanned = sum(1 for item in results if all(
                item["timeframes"].get(frame, {}).get("status") == "complete" for frame in TIMEFRAMES
            ))
            failed = max(0, len(selected) - scanned)
            finished = self.clock()
            requested = len(selected)
            status = "completed" if requested > 0 and scanned == requested and not restricted and not failures else "partial" if scanned > 0 else "unavailable"
            if status == "completed":
                self._last_successful_scan_at = finished.isoformat()
            result = {
                "schema_version": "1.0", "scan_id": scan_id, "status": status,
                "last_successful_scan_at": self._last_successful_scan_at,
                "started_at": started.isoformat(), "completed_at": finished.isoformat(),
                "source": self.adapter.source, "exchange": "Binance",
                "market_type": "USD-M Futures USDT perpetual",
                "requested_symbol_count": limit, "eligible_symbol_count": len(eligible),
                "selected_symbol_count": len(selected), "scanned_symbol_count": scanned, "attempted_symbol_count": len(results),
                "failed_symbol_count": failed, "coverage_pct": round(scanned / requested * 100, 2) if requested else 0,
                "signal_counts": {key: sum(1 for item in results if item["signal"] == key) for key in ("BUY", "SELL", "WAIT", "INSUFFICIENT_DATA", "UNAVAILABLE")},
                "results": sorted(results, key=lambda item: (item["signal"] not in ("BUY", "SELL"), -(item.get("evidence_score") or 0), -item["quote_volume_24h"])),
                "errors": failures, "provider_restriction": restricted or {"active": False, "http_status": None},
                "cache_status": "fresh", "cache_age_seconds": 0,
                "limitations": [
                    "This is a synchronous, bounded, process-local scan; Render Free restarts clear its cache and cooldown.",
                    "The request uses Binance USD-M Futures public endpoints only; it never rotates providers to bypass restrictions.",
                    "Scores are heuristic evidence rankings, not probabilities of profit.",
                    "BTC-relative strength is calculated only from exactly aligned completed candle windows and is informational, not a BUY/SELL gate.",
                    "Funding/open-interest enrichment and conditional trade levels are intentionally omitted from the first-pass scanner.",
                    "A complete scan means every selected market returned validated candles on all three required timeframes; BUY/SELL additionally requires full directional alignment.",
                ],
            }
            self._cache, self._cached_at, self._cache_limit = deepcopy(result), time.monotonic(), limit
            return result

    def _fetch_one_timeframe(self, symbol, timeframe, server_time_ms):
        payload, url = self._get("/fapi/v1/klines", {"symbol": symbol, "interval": timeframe, "limit": CANDLE_LIMIT})
        received = self.clock()
        candles, age_ms = self._validate_candles(payload, symbol=symbol, timeframe=timeframe, server_time_ms=server_time_ms, received_at=received)
        analysis = self._timeframe_analysis(candles)
        return {
            "status": "complete", "source": self.adapter.source, "source_url": url,
            "received_at": received.isoformat(), "source_timestamp": analysis["source_timestamp"],
            "data_age_ms": age_ms, "analysis": analysis,
        }

    def _assemble_from_timeframes(self, candidate, rows):
        timeframes = {
            frame: rows.get(frame, {"status": "unavailable", "error": "No timeframe result."})
            for frame in TIMEFRAMES
        }
        signal = self._signal(timeframes)
        return {
            **candidate, "exchange": "Binance", "market_type": "USD-M Futures USDT perpetual",
            "timeframes": timeframes, "signal": signal["direction"],
            "evidence_score": signal["score"], "score_components": signal["components"],
            "signal_reason": signal["reason"],
        }
