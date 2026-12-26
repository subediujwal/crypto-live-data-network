"""Conservative Binance USD-M whole-market candle collection.

Uses only public Futures endpoints and a caller-supplied existing
BinanceFuturesResearchAdapter. The scanner is deliberately sequential
(max_concurrency=1) until exchange weight and Render limits are measured.
It never falls back to Spot or calls per-symbol heavyweight research.
"""
from __future__ import annotations

from datetime import datetime, timezone
import threading
from typing import Iterable

from app.analysis.binance_futures_universe import discover_usdm_perpetual_pairs
from app.exchanges.binance_futures_research import BinanceFuturesResearchError


class FuturesScanBudgetExceeded(RuntimeError):
    pass


class BinanceFuturesCandleScanner:
    # Binance USD-M public endpoint weights (conservative documented costs).
    SERVER_TIME_WEIGHT = 1
    EXCHANGE_INFO_WEIGHT = 1
    ALL_TICKERS_WEIGHT = 40
    KLINE_WEIGHT = 1
    DEFAULT_REQUEST_WEIGHT_BUDGET = 120
    DEFAULT_MAX_PAIRS = 50
    MAX_PAIRS = 100
    INTERVALS = ("15m", "1h", "4h")

    def __init__(self, adapter, *, request_weight_budget: int = DEFAULT_REQUEST_WEIGHT_BUDGET,
                 max_pairs: int = DEFAULT_MAX_PAIRS, candle_limit: int = 100,
                 max_ticker_age_ms: int = 90_000):
        if isinstance(request_weight_budget, bool) or not isinstance(request_weight_budget, int) or request_weight_budget < 43:
            raise ValueError("request_weight_budget must be an integer of at least 43.")
        if isinstance(max_pairs, bool) or not isinstance(max_pairs, int) or not 1 <= max_pairs <= self.MAX_PAIRS:
            raise ValueError(f"max_pairs must be between 1 and {self.MAX_PAIRS}.")
        if isinstance(candle_limit, bool) or not isinstance(candle_limit, int) or not 30 <= candle_limit <= 499:
            raise ValueError("candle_limit must be between 30 and 499 so one extra row can be requested for an in-progress candle.")
        if isinstance(max_ticker_age_ms, bool) or not isinstance(max_ticker_age_ms, int) or max_ticker_age_ms < 0:
            raise ValueError("max_ticker_age_ms must be a non-negative integer.")
        self.adapter = adapter
        self.request_weight_budget = request_weight_budget
        self.max_pairs = max_pairs
        self.candle_limit = candle_limit
        self.max_ticker_age_ms = max_ticker_age_ms
        self._weight_used = 0
        self._budget_lock = threading.Lock()

    def _get_json(self, path: str, params: dict | None, weight: int):
        with self._budget_lock:
            if self._weight_used + weight > self.request_weight_budget:
                raise FuturesScanBudgetExceeded(
                    f"Scan request-weight budget exhausted before {path}; "
                    f"used={self._weight_used}, requested={weight}, "
                    f"budget={self.request_weight_budget}."
                )
            self._weight_used += weight
        return self.adapter._get_json(path, params)

    @staticmethod
    def _error_status(exc: Exception) -> dict:
        return {
            "status": "unavailable",
            "error": {
                "message": str(exc),
                "upstream_status": getattr(exc, "status_code", None),
                "retry_after": getattr(exc, "retry_after", None),
            },
        }

    def _fetch_candles(self, symbol: str, interval: str, server_time_ms: int) -> dict:
        try:
            payload, url = self._get_json(
                "/fapi/v1/klines",
                {"symbol": symbol, "interval": interval, "limit": self.candle_limit + 1},
                self.KLINE_WEIGHT,
            )
            received_at = datetime.now(timezone.utc).isoformat()
            section = self.adapter._closed_candles(
                payload, server_time_ms, interval, received_at,
                finality_reference="binance_server_time",
            )
            section["source_url"] = url
            section["requested_candles"] = self.candle_limit
            section["returned_candles"] = section.get("closed_candle_count", 0)
            section["interval"] = interval
            if section.get("status") == "available" and section["returned_candles"] < self.candle_limit:
                section["status"] = "partial"
                section["error"] = {
                    "message": "Fewer completed candles than requested; historical coverage is incomplete.",
                    "requested_candles": self.candle_limit,
                    "returned_candles": section["returned_candles"],
                }
            return section
        except FuturesScanBudgetExceeded as exc:
            return {
                "status": "not_requested_budget_exhausted",
                "interval": interval,
                "data": None,
                "error": {"message": str(exc)},
            }
        except BinanceFuturesResearchError as exc:
            result = self._error_status(exc)
            result.update({
                "interval": interval,
                "source": self.adapter.source,
                "source_url": f"{self.adapter.base_url}/fapi/v1/klines",
                "received_at": datetime.now(timezone.utc).isoformat(),
                "data": None,
            })
            return result

    def scan(self) -> dict:
        """Discover the eligible market and collect bounded completed candles.

        This first integration intentionally uses one worker. It ensures the
        adapter's shared 418/429 cooldown and scan-wide weight budget cannot
        be raced by concurrent market requests.
        """
        self._weight_used = 0
        generated_at = datetime.now(timezone.utc).isoformat()
        sections = {}
        try:
            server_payload, server_url = self._get_json(
                "/fapi/v1/time", None, self.SERVER_TIME_WEIGHT
            )
            if not isinstance(server_payload, dict):
                raise BinanceFuturesResearchError("Invalid Binance server-time response.")
            server_time_ms = self.adapter._source_timestamp_ms("server_time", server_payload)
            if not isinstance(server_time_ms, int) or isinstance(server_time_ms, bool) or server_time_ms <= 0:
                raise BinanceFuturesResearchError("Binance server time is missing or invalid.")
            server_age_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - server_time_ms
            if not -5_000 <= server_age_ms <= self.adapter.max_age_ms["server_time"]:
                raise BinanceFuturesResearchError("Binance server-time observation is stale.")
            sections["server_time"] = {
                "status": "available",
                "source": self.adapter.source,
                "source_url": server_url,
                "server_time_ms": server_time_ms,
                "age_ms_at_receipt": server_age_ms,
            }
        except (BinanceFuturesResearchError, FuturesScanBudgetExceeded) as exc:
            sections["server_time"] = self._error_status(exc)
            return self._result(
                generated_at, sections, None, None,
                status="unavailable", error="Fresh Binance server time is required to prove candle finality.",
            )

        try:
            exchange_info, exchange_url = self._get_json(
                "/fapi/v1/exchangeInfo", None, self.EXCHANGE_INFO_WEIGHT
            )
            if not isinstance(exchange_info, dict) or not isinstance(exchange_info.get("symbols"), list):
                raise BinanceFuturesResearchError("Invalid Binance Futures exchangeInfo response.")
            sections["exchange_info"] = {
                "status": "available", "source": self.adapter.source,
                "source_url": exchange_url, "market_rows": len(exchange_info["symbols"]),
            }
        except (BinanceFuturesResearchError, FuturesScanBudgetExceeded) as exc:
            sections["exchange_info"] = self._error_status(exc)
            return self._result(
                generated_at, sections, None, None,
                status="unavailable", error="Futures contract discovery failed; no market scan was attempted.",
            )

        try:
            tickers, ticker_url = self._get_json(
                "/fapi/v1/ticker/24hr", None, self.ALL_TICKERS_WEIGHT
            )
            if not isinstance(tickers, list):
                raise BinanceFuturesResearchError("Invalid Binance Futures 24-hour ticker response.")
            sections["tickers_24h"] = {
                "status": "available", "source": self.adapter.source,
                "source_url": ticker_url, "ticker_rows": len(tickers),
            }
        except (BinanceFuturesResearchError, FuturesScanBudgetExceeded) as exc:
            sections["tickers_24h"] = self._error_status(exc)
            return self._result(
                generated_at, sections, None, None,
                status="unavailable", error="Futures ticker retrieval failed; no liquidity-ranked scan was attempted.",
            )

        try:
            universe = discover_usdm_perpetual_pairs(
                exchange_info, tickers, server_time_ms=server_time_ms,
                max_pairs=self.max_pairs,
                max_ticker_age_ms=self.max_ticker_age_ms,
            )
        except (TypeError, ValueError) as exc:
            sections["universe"] = self._error_status(exc)
            return self._result(
                generated_at, sections, None, None,
                status="unavailable", error="Futures universe validation failed.",
            )
        sections["universe"] = {
            "status": universe["status"],
            "counts": universe["counts"],
            "coverage": universe["coverage"],
            "rejection_counts": universe["rejection_counts"],
        }

        results = []
        for market in universe["pairs"]:
            symbol = market["symbol"]
            interval_results = {}
            for interval in self.INTERVALS:
                if market["ticker_status"] != "fresh":
                    interval_results[interval] = {
                        "status": "not_requested_ticker_unavailable",
                        "interval": interval,
                        "data": None,
                        "error": {"message": "A fresh 24-hour Futures ticker is required before requesting candles for liquidity ranking."},
                    }
                else:
                    interval_results[interval] = self._fetch_candles(symbol, interval, server_time_ms)
            results.append({
                "symbol": symbol,
                "base_asset": market["base_asset"],
                "quote_asset": market["quote_asset"],
                "liquidity_rank": market["liquidity_rank"],
                "quote_volume_24h": market["quote_volume_24h"],
                "ticker_status": market["ticker_status"],
                "candles": interval_results,
            })

        requested = len(results) * len(self.INTERVALS)
        completed = sum(
            section.get("status") == "available"
            for row in results for section in row["candles"].values()
        )
        partial = sum(
            section.get("status") == "partial"
            for row in results for section in row["candles"].values()
        )
        unavailable = sum(
            section.get("status") == "unavailable"
            for row in results for section in row["candles"].values()
        )
        budget_skipped = sum(
            section.get("status") == "not_requested_budget_exhausted"
            for row in results for section in row["candles"].values()
        )
        ticker_skipped = sum(
            section.get("status") == "not_requested_ticker_unavailable"
            for row in results for section in row["candles"].values()
        )
        scan_status = (
            "complete" if completed == requested and not universe["coverage"]["is_partial"]
            else "partial" if completed or partial else "unavailable"
        )
        sections["candles"] = {
            "status": scan_status,
            "intervals": list(self.INTERVALS),
            "requested_symbol_interval_pairs": requested,
            "completed_symbol_interval_pairs": completed,
            "partial_symbol_interval_pairs": partial,
            "unavailable_symbol_interval_pairs": unavailable,
            "budget_skipped_symbol_interval_pairs": budget_skipped,
            "ticker_unavailable_symbol_interval_pairs": ticker_skipped,
            "finality_reference": "binance_server_time",
        }
        return self._result(
            generated_at, sections, universe, results, status=scan_status,
            error=None if completed else "No completed candle sets were collected.",
        )

    def _result(self, generated_at: str, sections: dict, universe, results,
                *, status: str, error: str | None) -> dict:
        return {
            "schema_version": "1.0",
            "research_type": "binance_usdm_futures_universe_candles",
            "exchange": "binance_futures",
            "contract_type": "USD-M perpetual",
            "source": self.adapter.source,
            "generated_at": generated_at,
            "status": status,
            "live_verified": False,
            "trading_enabled": False,
            "request_budget": {
                "weight_limit": self.request_weight_budget,
                "weight_used": self._weight_used,
                "weight_remaining": max(0, self.request_weight_budget - self._weight_used),
                "max_concurrency": 1,
            },
            "sections": sections,
            "universe": universe,
            "results": results,
            "error": error,
            "limitations": [
                "Read-only public Binance USD-M Futures market-data endpoints only.",
                "No Spot fallback, account endpoints, API keys, positions or order functions.",
                "Candles are accepted only when their close time precedes fresh Binance server time.",
                "Requests are sequential (one worker) pending measured provider and hosting limits.",
                "This is data collection only; it does not calculate or recommend trading signals.",
            ],
        }
