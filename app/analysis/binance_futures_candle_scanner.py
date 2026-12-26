"""Conservative Binance USD-M whole-market candle collection.

Uses only public Futures endpoints and a caller-supplied existing
BinanceFuturesResearchAdapter. The scanner is deliberately sequential
(max_concurrency=1) until exchange weight and Render limits are measured.
It never falls back to Spot or calls per-symbol heavyweight research.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import threading
import time
from typing import Iterable

from app.analysis.binance_futures_universe import discover_usdm_perpetual_pairs
from app.exchanges.binance_futures_research import BinanceFuturesResearchError


class FuturesScanBudgetExceeded(RuntimeError):
    pass


class BinanceFuturesCandleScanner:
    # Binance USD-M public endpoint weights from the official request-weight tables.
    SERVER_TIME_WEIGHT = 1
    EXCHANGE_INFO_WEIGHT = 1
    ALL_TICKERS_WEIGHT = 40
    DEFAULT_REQUEST_WEIGHT_BUDGET = 342
    DEFAULT_MAX_PAIRS = 50
    MAX_PAIRS = 100
    INTERVALS = ("15m", "1h", "4h")

    def __init__(self, adapter, *, request_weight_budget: int = DEFAULT_REQUEST_WEIGHT_BUDGET,
                 max_pairs: int = DEFAULT_MAX_PAIRS, candle_limit: int = 100,
                 max_ticker_age_ms: int = 90_000, monotonic_clock=None):
        if isinstance(request_weight_budget, bool) or not isinstance(request_weight_budget, int):
            raise ValueError("request_weight_budget must be an integer.")
        if isinstance(max_pairs, bool) or not isinstance(max_pairs, int) or not 1 <= max_pairs <= self.MAX_PAIRS:
            raise ValueError(f"max_pairs must be between 1 and {self.MAX_PAIRS}.")
        if isinstance(candle_limit, bool) or not isinstance(candle_limit, int) or not 30 <= candle_limit <= 499:
            raise ValueError("candle_limit must be between 30 and 499 so two extra rows can cover a candle boundary crossed after the server-time snapshot.")
        minimum_budget = self.SERVER_TIME_WEIGHT + self.EXCHANGE_INFO_WEIGHT + self.ALL_TICKERS_WEIGHT + self._kline_weight(candle_limit + 2)
        if request_weight_budget < minimum_budget:
            raise ValueError(f"request_weight_budget must be at least {minimum_budget} for discovery plus one kline request.")
        if isinstance(max_ticker_age_ms, bool) or not isinstance(max_ticker_age_ms, int) or max_ticker_age_ms < 0:
            raise ValueError("max_ticker_age_ms must be a non-negative integer.")
        self.adapter = adapter
        self.request_weight_budget = request_weight_budget
        self.max_pairs = max_pairs
        self.candle_limit = candle_limit
        self.kline_weight = self._kline_weight(candle_limit + 2)
        self.max_ticker_age_ms = max_ticker_age_ms
        self._monotonic_clock = monotonic_clock or time.monotonic
        self._weight_used = 0
        self._budget_lock = threading.Lock()

    @staticmethod
    def _kline_weight(limit: int) -> int:
        """Binance USD-M /fapi/v1/klines weight bands by requested LIMIT."""
        if limit < 1:
            raise ValueError("Kline limit must be positive.")
        if limit < 100:
            return 1
        if limit < 500:
            return 2
        if limit <= 1000:
            return 5
        return 10

    def _get_json(self, path: str, params: dict | None, weight: int, *, on_reserved=None):
        with self._budget_lock:
            if self._weight_used + weight > self.request_weight_budget:
                raise FuturesScanBudgetExceeded(
                    f"Scan request-weight budget exhausted before {path}; "
                    f"used={self._weight_used}, requested={weight}, "
                    f"budget={self.request_weight_budget}."
                )
            self._weight_used += weight
            reserved = self._weight_used
        # Persist reserved weight before network I/O so a process restart cannot
        # silently reset the scan-wide budget and repeat an unrecorded request.
        if on_reserved is not None:
            on_reserved(reserved)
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

    @staticmethod
    def _is_provider_halt(exc: Exception) -> bool:
        status = getattr(exc, "status_code", None)
        return status in (403, 418, 429, 451) or (
            isinstance(status, int) and 500 <= status < 600
        )

    def _fetch_candles(self, symbol: str, interval: str, server_time_ms: int, *, on_reserved=None) -> dict:
        try:
            payload, url = self._get_json(
                "/fapi/v1/klines",
                {"symbol": symbol, "interval": interval, "limit": self.candle_limit + 2},
                self.kline_weight,
                on_reserved=on_reserved,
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

    def scan(self, *, checkpoint: dict | None = None, checkpoint_callback=None) -> dict:
        """Run or resume a bounded scan with durable symbol/timeframe checkpoints.

        Reserved request weight is checkpointed before every outbound request.
        Completed intervals are never fetched again after a worker restart.
        Provider blocks (403/418/429/451/5xx) are persisted and never retried
        automatically by a recovered job.
        """
        saved = checkpoint.get("futures_scan") if isinstance(checkpoint, dict) else None
        state = deepcopy(saved) if isinstance(saved, dict) else {}
        if isinstance(state.get("final_report"), dict):
            return deepcopy(state["final_report"])

        self._weight_used = max(0, int(state.get("weight_used", 0) or 0))
        generated_at = state.get("generated_at") or datetime.now(timezone.utc).isoformat()
        sections = state.get("sections") if isinstance(state.get("sections"), dict) else {}
        universe = state.get("universe_full") if isinstance(state.get("universe_full"), dict) else None
        results_by_symbol = state.get("results_by_symbol") if isinstance(state.get("results_by_symbol"), dict) else {}
        provider_halted = state.get("provider_halted") is True
        halt_details = state.get("provider_halt_details") if isinstance(state.get("provider_halt_details"), dict) else {}
        budget_exhausted = state.get("budget_exhausted") is True
        current_stage = state.get("current_stage", "scan_discovery")

        def persist(stage: str, *, completed: int | None = None, total: int | None = None,
                    changed_symbol: str | None = None, changed_interval: str | None = None):
            state.update({
                "generated_at": generated_at,
                "weight_used": self._weight_used,
                "sections": sections,
                "universe_full": None if stage == "completed" and isinstance(state.get("final_report"), dict) else universe,
                "results_by_symbol": {} if stage == "completed" and isinstance(state.get("final_report"), dict) else results_by_symbol,
                "provider_halted": provider_halted,
                "provider_halt_details": halt_details,
                "budget_exhausted": budget_exhausted,
                "current_stage": stage,
            })
            if checkpoint_callback is not None:
                done = completed if completed is not None else len(results_by_symbol)
                count = total if total is not None else (len(universe.get("pairs", [])) if isinstance(universe, dict) else 1)
                # Do not deep-copy/serialize the accumulated candle universe on
                # every weight reservation. Send only the symbol whose interval
                # section changed; the SQLite store merges it into normalized rows.
                checkpoint_state = {key: value for key, value in state.items() if key != "results_by_symbol"}
                if stage == "completed" and isinstance(state.get("final_report"), dict):
                    checkpoint_state["results_by_symbol"] = {}
                elif changed_symbol and isinstance(results_by_symbol.get(changed_symbol), dict):
                    changed_market = deepcopy(results_by_symbol[changed_symbol])
                    if changed_interval and isinstance(changed_market.get("candles"), dict):
                        changed_market["candles"] = {
                            changed_interval: changed_market["candles"].get(changed_interval)
                        }
                    checkpoint_state["results_by_symbol_delta"] = {changed_symbol: changed_market}
                checkpoint_callback(
                    {"schema_version": 1, "current_stage": "futures_scan", "futures_scan": checkpoint_state},
                    {"stage": stage, "completed": done, "total": max(1, count)},
                )

        def reserve_weight(value: int):
            state["weight_used"] = value
            persist(current_stage)

        def stop_for_provider(exc: Exception):
            nonlocal provider_halted, halt_details
            if self._is_provider_halt(exc):
                provider_halted = True
                halt_details = {
                    "status": getattr(exc, "status_code", None),
                    "reason": str(exc),
                    "retry_after": getattr(exc, "retry_after", None),
                }

        # A previous provider block is terminal for this job. Do not probe the
        # exchange again after restart because the adapter's cooldown is process-local.
        if provider_halted or budget_exhausted:
            return self._finalize(
                generated_at, sections, universe, results_by_symbol,
                halt_details=halt_details, budget_exhausted=budget_exhausted,
                state=state, persist=persist,
                error="Provider circuit breaker is open." if provider_halted else "Scan-wide request-weight budget was exhausted.",
            )

        # If all requested intervals are already checkpointed, no further
        # provider call is needed; the downstream quality gate will assess age.
        saved_pairs = universe.get("pairs", []) if isinstance(universe, dict) else []
        all_intervals_checkpointed = bool(saved_pairs) and all(
            isinstance(results_by_symbol.get(market.get("symbol")), dict)
            and all(
                interval in results_by_symbol[market.get("symbol")].get("candles", {})
                for interval in self.INTERVALS
            )
            for market in saved_pairs
        )
        if all_intervals_checkpointed:
            return self._finalize(
                generated_at, sections, universe, results_by_symbol,
                halt_details=halt_details, budget_exhausted=budget_exhausted,
                state=state, persist=persist,
            )

        # Server time is refreshed on every worker invocation that still needs
        # requests. It is the only permitted finality reference for new candles.
        try:
            current_stage = "server_time"
            server_payload, server_url = self._get_json(
                "/fapi/v1/time", None, self.SERVER_TIME_WEIGHT, on_reserved=reserve_weight
            )
            if not isinstance(server_payload, dict):
                raise BinanceFuturesResearchError("Invalid Binance server-time response.")
            server_time_ms = self.adapter._source_timestamp_ms("server_time", server_payload)
            if not isinstance(server_time_ms, int) or isinstance(server_time_ms, bool) or server_time_ms <= 0:
                raise BinanceFuturesResearchError("Binance server time is missing or invalid.")
            server_age_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - server_time_ms
            scan_started_monotonic = self._monotonic_clock()
            if not -5_000 <= server_age_ms <= self.adapter.max_age_ms["server_time"]:
                raise BinanceFuturesResearchError("Binance server-time observation is stale.")
            sections["server_time"] = {
                "status": "available",
                "source": self.adapter.source,
                "source_url": server_url,
                "server_time_ms": server_time_ms,
                "age_ms_at_receipt": server_age_ms,
            }
            persist("scan_discovery")
        except (BinanceFuturesResearchError, FuturesScanBudgetExceeded) as exc:
            stop_for_provider(exc)
            sections["server_time"] = self._error_status(exc)
            if isinstance(exc, FuturesScanBudgetExceeded):
                budget_exhausted = True
            persist("scan_discovery")
            return self._finalize(
                generated_at, sections, universe, results_by_symbol,
                halt_details=halt_details, budget_exhausted=budget_exhausted,
                state=state, persist=persist,
                error="Fresh Binance server time is required to prove candle finality.",
            )

        # Reuse the original ranked universe on resume, but never trust its old
        # ticker freshness beyond the configured age window.
        if universe is None:
            try:
                current_stage = "exchange_info"
                exchange_info, exchange_url = self._get_json(
                    "/fapi/v1/exchangeInfo", None, self.EXCHANGE_INFO_WEIGHT, on_reserved=reserve_weight
                )
                if not isinstance(exchange_info, dict) or not isinstance(exchange_info.get("symbols"), list):
                    raise BinanceFuturesResearchError("Invalid Binance Futures exchangeInfo response.")
                sections["exchange_info"] = {
                    "status": "available", "source": self.adapter.source,
                    "source_url": exchange_url, "market_rows": len(exchange_info["symbols"]),
                }
                persist("scan_discovery")

                current_stage = "tickers_24h"
                tickers, ticker_url = self._get_json(
                    "/fapi/v1/ticker/24hr", None, self.ALL_TICKERS_WEIGHT, on_reserved=reserve_weight
                )
                if not isinstance(tickers, list):
                    raise BinanceFuturesResearchError("Invalid Binance Futures 24-hour ticker response.")
                sections["tickers_24h"] = {
                    "status": "available", "source": self.adapter.source,
                    "source_url": ticker_url, "ticker_rows": len(tickers),
                }
                universe = discover_usdm_perpetual_pairs(
                    exchange_info, tickers, server_time_ms=server_time_ms,
                    max_pairs=self.max_pairs, max_ticker_age_ms=self.max_ticker_age_ms,
                )
                sections["universe"] = {
                    "status": universe["status"], "counts": universe["counts"],
                    "coverage": universe["coverage"], "rejection_counts": universe["rejection_counts"],
                }
                persist("candle_collection", completed=0, total=len(universe["pairs"]))
            except (BinanceFuturesResearchError, FuturesScanBudgetExceeded, TypeError, ValueError) as exc:
                stop_for_provider(exc)
                sections[current_stage] = self._error_status(exc)
                if isinstance(exc, FuturesScanBudgetExceeded):
                    budget_exhausted = True
                persist("scan_discovery")
                return self._finalize(
                    generated_at, sections, universe, results_by_symbol,
                    halt_details=halt_details, budget_exhausted=budget_exhausted,
                    state=state, persist=persist,
                    error="Futures discovery failed; no unvalidated market scan was attempted.",
                )
        else:
            # Re-evaluate the original ticker timestamps against fresh server time.
            selected_fresh = selected_stale = selected_other = 0
            for market in universe.get("pairs", []):
                stamp = market.get("ticker_close_time_ms")
                age = server_time_ms - stamp if isinstance(stamp, int) else None
                market["ticker_age_ms"] = age
                if age is None or age < -5_000 or age > self.max_ticker_age_ms:
                    market["ticker_status"] = "stale"
                if market.get("ticker_status") == "fresh":
                    selected_fresh += 1
                elif market.get("ticker_status") == "stale":
                    selected_stale += 1
                else:
                    selected_other += 1
            universe.setdefault("coverage", {})["resume_ticker_freshness"] = {
                "evaluated_against_server_time_ms": server_time_ms,
                "selected_fresh": selected_fresh,
                "selected_stale": selected_stale,
                "selected_other_unavailable": selected_other,
                "max_ticker_age_ms": self.max_ticker_age_ms,
                "interpretation": "Selected ticker timestamps were rechecked on resume; stale selections are not used for new candle requests.",
            }
            sections.setdefault("universe", {})["resume_ticker_freshness"] = universe["coverage"]["resume_ticker_freshness"]

        results = results_by_symbol
        pairs = universe.get("pairs", []) if isinstance(universe, dict) else []
        total_pairs = len(pairs)
        # Ticker freshness is a ranking-time snapshot. Do not age it out as
        # sequential candle requests progress: ticker data determines the
        # shortlist, while each candle section has its own finality/quality gate.
        selected_fresh = sum(market.get("ticker_status") == "fresh" for market in pairs)
        selected_stale = sum(market.get("ticker_status") == "stale" for market in pairs)
        selected_other = total_pairs - selected_fresh - selected_stale
        for market_index, market in enumerate(pairs):
            symbol = market["symbol"]
            existing = results.get(symbol) if isinstance(results.get(symbol), dict) else {}
            interval_results = existing.get("candles") if isinstance(existing.get("candles"), dict) else {}
            interval_results = dict(interval_results)
            for interval in self.INTERVALS:
                if interval in interval_results:
                    continue
                if provider_halted:
                    interval_results[interval] = {
                        "status": "not_requested_provider_halted", "interval": interval,
                        "data": None, "error": {"message": "Provider circuit breaker is open; no further requests were sent."},
                    }
                elif budget_exhausted:
                    interval_results[interval] = {
                        "status": "not_requested_budget_exhausted", "interval": interval,
                        "data": None, "error": {"message": "Scan-wide request-weight budget was exhausted."},
                    }
                elif market.get("ticker_status") != "fresh":
                    interval_results[interval] = {
                        "status": "not_requested_ticker_unavailable", "interval": interval,
                        "data": None,
                        "error": {"message": "A fresh 24-hour Futures ticker is required before candle collection."},
                    }
                else:
                    current_stage = f"candles_{symbol}_{interval}"
                    try:
                        interval_results[interval] = self._fetch_candles(
                            symbol, interval, server_time_ms, on_reserved=reserve_weight
                        )
                    except Exception as exc:
                        # The adapter's expected upstream errors are handled in
                        # _fetch_candles; this guard preserves the job checkpoint.
                        interval_results[interval] = {
                            "status": "unavailable", "interval": interval, "data": None,
                            "error": {"message": str(exc), "upstream_status": getattr(exc, "status_code", None)},
                        }
                        stop_for_provider(exc)
                    section = interval_results[interval]
                    error = section.get("error") if isinstance(section, dict) else None
                    upstream_status = error.get("upstream_status") if isinstance(error, dict) else None
                    if upstream_status in (403, 418, 429, 451) or (
                        isinstance(upstream_status, int) and 500 <= upstream_status < 600
                    ):
                        provider_halted = True
                        halt_details = {
                            "status": upstream_status,
                            "reason": error.get("message"),
                            "retry_after": error.get("retry_after"),
                        }
                    if section.get("status") == "not_requested_budget_exhausted":
                        budget_exhausted = True

                results[symbol] = {
                    "symbol": symbol,
                    "base_asset": market["base_asset"],
                    "quote_asset": market["quote_asset"],
                    "liquidity_rank": market["liquidity_rank"],
                    "quote_volume_24h": market["quote_volume_24h"],
                    "ticker_status": market["ticker_status"],
                    "candles": interval_results,
                }
                persist("candle_collection", completed=market_index, total=total_pairs, changed_symbol=symbol, changed_interval=interval)

            results[symbol] = {
                "symbol": symbol,
                "base_asset": market["base_asset"],
                "quote_asset": market["quote_asset"],
                "liquidity_rank": market["liquidity_rank"],
                "quote_volume_24h": market["quote_volume_24h"],
                "ticker_status": market["ticker_status"],
                "candles": interval_results,
            }
            persist("candle_collection", completed=market_index + 1, total=total_pairs)

        if isinstance(universe, dict):
            scan_freshness = {
                "evaluated_against_server_time_ms": server_time_ms,
                "scan_elapsed_ms": max(0, int((self._monotonic_clock() - scan_started_monotonic) * 1000)),
                "selected_fresh": selected_fresh,
                "selected_stale": selected_stale,
                "selected_other_unavailable": selected_other,
                "max_ticker_age_ms": self.max_ticker_age_ms,
                "interpretation": "Ticker freshness is evaluated once when the ranked universe is created (or once against fresh server time on resume). It is not aged out during sequential candle collection; candle finality and quality are validated separately.",
            }
            universe.setdefault("coverage", {})["ticker_freshness_at_scan_start"] = scan_freshness
            sections.setdefault("universe", {})["ticker_freshness_at_scan_start"] = scan_freshness

        return self._finalize(
            generated_at, sections, universe, results,
            halt_details=halt_details, budget_exhausted=budget_exhausted,
            state=state, persist=persist,
        )

    def _finalize(self, generated_at, sections, universe, results_by_symbol, *,
                  halt_details, budget_exhausted, state, persist, error=None):
        ordered_results = []
        pairs = universe.get("pairs", []) if isinstance(universe, dict) else []
        for market in pairs:
            symbol = market.get("symbol")
            existing = results_by_symbol.get(symbol) if isinstance(results_by_symbol.get(symbol), dict) else {}
            candles = dict(existing.get("candles")) if isinstance(existing.get("candles"), dict) else {}
            for interval in self.INTERVALS:
                if interval in candles:
                    continue
                if halt_details:
                    skipped_status = "not_requested_provider_halted"
                    message = "Provider circuit breaker is open; no further requests were sent."
                elif budget_exhausted:
                    skipped_status = "not_requested_budget_exhausted"
                    message = "Scan-wide request-weight budget was exhausted."
                elif market.get("ticker_status") != "fresh":
                    skipped_status = "not_requested_ticker_unavailable"
                    message = "A fresh 24-hour Futures ticker was unavailable."
                else:
                    skipped_status = "not_requested_interrupted"
                    message = "The scan ended before this symbol/timeframe request was attempted."
                candles[interval] = {
                    "status": skipped_status, "interval": interval, "data": None,
                    "error": {"message": message},
                }
            ordered_results.append({
                "symbol": symbol,
                "base_asset": market.get("base_asset"),
                "quote_asset": market.get("quote_asset"),
                "liquidity_rank": market.get("liquidity_rank"),
                "quote_volume_24h": market.get("quote_volume_24h"),
                "ticker_status": market.get("ticker_status"),
                "candles": candles,
            })
        requested = len(pairs) * len(self.INTERVALS)
        all_sections = [section for row in ordered_results for section in row["candles"].values()]
        completed = sum(section.get("status") == "available" for section in all_sections)
        partial = sum(section.get("status") == "partial" for section in all_sections)
        unavailable = sum(section.get("status") == "unavailable" for section in all_sections)
        budget_skipped = sum(section.get("status") == "not_requested_budget_exhausted" for section in all_sections)
        ticker_skipped = sum(section.get("status") == "not_requested_ticker_unavailable" for section in all_sections)
        provider_skipped = sum(section.get("status") == "not_requested_provider_halted" for section in all_sections)
        interrupted_skipped = sum(section.get("status") == "not_requested_interrupted" for section in all_sections)
        scan_status = (
            "complete" if requested and completed == requested and not universe["coverage"]["is_partial"]
            else "partial" if completed or partial
            else "unavailable"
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
            "provider_halted_symbol_interval_pairs": provider_skipped,
            "interrupted_symbol_interval_pairs": interrupted_skipped,
            "finality_reference": "binance_server_time",
            "provider_circuit_breaker": {
                "halted": bool(halt_details),
                "upstream_status": halt_details.get("status"),
                "reason": halt_details.get("reason"),
                "retry_after": halt_details.get("retry_after"),
            },
        }
        report = self._result(
            generated_at, sections, universe, ordered_results if universe is not None else None,
            status=scan_status,
            error=error or (None if completed else "No completed candle sets were collected."),
        )
        state["final_report"] = deepcopy(report)
        persist("completed", completed=len(ordered_results), total=max(1, len(ordered_results)))
        return report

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
                "weight_per_kline_request": self.kline_weight,
                "default_request_weight_budget": self.DEFAULT_REQUEST_WEIGHT_BUDGET,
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
