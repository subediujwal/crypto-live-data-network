"""One venue, one symbol, one self-describing snapshot for AI clients.

Freshness is judged from exchange event time, never from receipt time alone.
Venues are never merged and no fallback venue is substituted.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.exchanges.binance import ExchangeDataError

SCHEMA_VERSION = "1.0"
INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
EXCHANGES = ("binance", "bybit", "coinbase")
_COINBASE_GRANULARITY = {"1m": "ONE_MINUTE", "5m": "FIVE_MINUTE", "15m": "FIFTEEN_MINUTE",
                         "1h": "ONE_HOUR", "4h": "FOUR_HOUR", "1d": "ONE_DAY"}
MAX_CANDLES = 200
_GRACE_SECONDS = 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _error(section: str, exc: ExchangeDataError) -> dict:
    return {"section": section, "message": str(exc), "upstream_status": exc.status_code,
            "retry_after": exc.retry_after}


class SnapshotService:
    def __init__(self, *, binance, bybit, coinbase, clock=_now):
        self.binance, self.bybit, self.coinbase = binance, bybit, coinbase
        self.clock = clock

    def snapshot(self, exchange: str, symbol: str, interval: str = "1h",
                 candles: int = 50, max_age_seconds: int = 30) -> dict:
        exchange = str(exchange).strip().lower()
        symbol = str(symbol).strip().upper()
        if exchange not in EXCHANGES:
            raise ValueError("exchange must be binance, bybit or coinbase.")
        if interval not in INTERVAL_SECONDS:
            raise ValueError("interval must be one of " + ", ".join(INTERVAL_SECONDS) + ".")
        if isinstance(candles, bool) or not isinstance(candles, int) or not 2 <= candles <= MAX_CANDLES:
            raise ValueError(f"candles must be an integer between 2 and {MAX_CANDLES}.")
        if isinstance(max_age_seconds, bool) or not isinstance(max_age_seconds, int) or not 1 <= max_age_seconds <= 300:
            raise ValueError("max_age_seconds must be between 1 and 300.")

        errors: list[dict] = []
        trade = series = None
        try:
            trade = self._trade(exchange, symbol, max_age_seconds)
        except ExchangeDataError as exc:
            errors.append(_error("last_trade", exc))
        try:
            series = self._candles(exchange, symbol, interval, candles)
        except ExchangeDataError as exc:
            errors.append(_error("candles", exc))

        if trade is None and series is None:
            status = "unavailable"
        elif trade is not None and not trade["live_verified"]:
            status = "stale"
        elif trade is None or series is None or not (series["current"] and series["continuous"]):
            status = "partial"
        else:
            status = "live"
        return {
            "schema_version": SCHEMA_VERSION, "exchange": exchange, "market": "spot",
            "symbol": symbol, "generated_at": self.clock().isoformat(), "status": status,
            "live_verified": bool(trade and trade["live_verified"]),
            "last_trade": trade, "candles": series, "errors": errors,
            "usage_notes": [
                "live_verified covers last_trade only, at the time of generated_at.",
                "Candle times are interval boundaries, not trade times.",
                "Research information only, not a trading instruction.",
            ],
            "attribution": f"{exchange.title()} public market data. The exchange does not endorse this service.",
        }

    def _trade(self, exchange: str, symbol: str, max_age_seconds: int) -> dict:
        raw = getattr(self, exchange).get_recent_trade(symbol, max_age_seconds)
        event, received = _parse(raw["source_timestamp"]), _parse(raw["received_at"])
        age_ms = int((received - event).total_seconds() * 1000)
        return {
            "price": raw["price"], "size": raw["size"], "trade_id": str(raw["trade_id"]),
            "event_time": raw["source_timestamp"], "received_at": raw["received_at"],
            "age_ms": age_ms, "max_age_ms": max_age_seconds * 1000,
            "live_verified": bool(raw["live_verified"]), "source_url": raw["source_url"],
        }

    def _candles(self, exchange: str, symbol: str, interval: str, count: int) -> dict:
        seconds = INTERVAL_SECONDS[interval]
        # Ask for one extra: the newest bucket is usually still forming.
        if exchange == "binance":
            raw = self.binance.get_klines(symbol, interval, count + 1,
                                          server_time_ms=self.binance.get_server_time_ms())
            reference = "exchange_server_time"
        elif exchange == "bybit":
            raw = self.bybit.get_klines(symbol, interval, count + 1)
            reference = "exchange_server_time"
        else:
            end = int(self.clock().timestamp())
            raw = self.coinbase.get_candles(symbol, _COINBASE_GRANULARITY[interval],
                                            end - seconds * (count + 1), end)
            reference = "local_receipt_time"
        rows = [row for row in raw["candles"] if row["is_closed"]][-count:]
        if not rows:
            raise ExchangeDataError(f"{exchange.title()} returned no completed candles.")
        opens = [_parse(row["open_time"]).timestamp() for row in rows]
        age = (self.clock() - _parse(rows[-1]["close_time"])).total_seconds()
        return {
            "interval": interval, "count": len(rows), "requested": count,
            "continuous": all(b - a == seconds for a, b in zip(opens, opens[1:])),
            "current": age <= seconds + _GRACE_SECONDS,
            "last_close_time": rows[-1]["close_time"], "finality_reference": reference,
            "received_at": raw["received_at"], "source_url": raw["source_url"],
            "completed": [{key: row[key] for key in
                           ("open_time", "close_time", "open", "high", "low", "close", "volume")}
                          for row in rows],
        }
