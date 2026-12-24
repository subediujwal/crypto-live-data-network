"""Binance USDⓈ-M public futures market-data adapter (no API key)."""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError


class BinanceUsdMFuturesAdapter(BinanceSpotAdapter):
    exchange = "binance_futures"
    source = "Binance USDⓈ-M Futures public REST API"
    base_url = "https://fapi.binance.com"

    @staticmethod
    def _symbol(value: str) -> str:
        symbol = str(value).strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{5,20}", symbol):
            raise ValueError("Use a valid USDⓈ-M futures symbol such as BTCUSDT.")
        return symbol

    def _request(self, path: str, params: dict):
        query = urlencode(params)
        return self._get_json(f"{self.base_url}{path}?{query}")

    @staticmethod
    def _timestamp(value):
        try:
            milliseconds = int(value)
            return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError, OSError):
            return None

    @staticmethod
    def _is_recent(value, max_age_seconds: int = 30):
        try:
            timestamp = int(value) / 1000
        except (TypeError, ValueError, OverflowError):
            return False
        age = datetime.now(timezone.utc).timestamp() - timestamp
        return 0 <= age <= max_age_seconds

    @staticmethod
    def _finite(value):
        try:
            parsed = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return parsed if math.isfinite(parsed) else None

    def get_mark_price(self, symbol: str) -> dict:
        symbol = self._symbol(symbol)
        payload = self._request("/fapi/v1/premiumIndex", {"symbol": symbol})
        if not isinstance(payload, dict) or payload.get("symbol") != symbol:
            raise ExchangeDataError("Binance Futures returned an invalid mark-price payload.")
        mark = self._finite(payload.get("markPrice"))
        index = self._finite(payload.get("indexPrice"))
        if mark is None or index is None or mark <= 0 or index <= 0:
            raise ExchangeDataError("Binance Futures mark/index price is missing or invalid.")
        timestamp = payload.get("time")
        recent = self._is_recent(timestamp)
        return {
            "exchange": self.exchange, "symbol": symbol, "source": self.source,
            "source_url": f"{self.base_url}/fapi/v1/premiumIndex",
            "mark_price": mark, "index_price": index,
            "estimated_settle_price": self._finite(payload.get("estimatedSettlePrice")),
            "last_funding_rate": self._finite(payload.get("lastFundingRate")),
            "interest_rate": self._finite(payload.get("interestRate")),
            "next_funding_time": self._timestamp(payload.get("nextFundingTime")),
            "source_timestamp": self._timestamp(timestamp),
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "verified_recent_futures_mark_price" if recent else "stale_futures_mark_price",
            "live_verified": recent,
        }

    def get_funding_history(self, symbol: str, limit: int = 20) -> dict:
        symbol = self._symbol(symbol)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
            raise ValueError("funding history limit must be between 1 and 200")
        payload = self._request("/fapi/v1/fundingRate", {"symbol": symbol, "limit": limit})
        if not isinstance(payload, list):
            raise ExchangeDataError("Binance Futures returned invalid funding history.")
        records = []
        for row in payload:
            if not isinstance(row, dict) or row.get("symbol") != symbol:
                continue
            rate = self._finite(row.get("fundingRate"))
            timestamp = self._timestamp(row.get("fundingTime"))
            if rate is None or timestamp is None:
                continue
            records.append({
                "funding_rate": rate, "funding_time": timestamp,
                "mark_price": self._finite(row.get("markPrice")),
                "rate_type": row.get("rateType"),
            })
        records.sort(key=lambda row: row["funding_time"])
        return {
            "exchange": self.exchange, "symbol": symbol, "source": self.source,
            "source_url": f"{self.base_url}/fapi/v1/fundingRate",
            "records": records, "record_count": len(records),
            "source_timestamp": records[-1]["funding_time"] if records else None,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "historical_funding_rates" if records else "empty_funding_history",
            "history_limit": limit, "history_order": "ascending",
        }

    def get_open_interest(self, symbol: str) -> dict:
        symbol = self._symbol(symbol)
        payload = self._request("/fapi/v1/openInterest", {"symbol": symbol})
        if not isinstance(payload, dict) or payload.get("symbol") != symbol:
            raise ExchangeDataError("Binance Futures returned invalid open-interest data.")
        quantity = self._finite(payload.get("openInterest"))
        if quantity is None or quantity < 0:
            raise ExchangeDataError("Binance Futures open interest is missing or invalid.")
        timestamp = payload.get("time")
        recent = self._is_recent(timestamp)
        return {
            "exchange": self.exchange, "symbol": symbol, "source": self.source,
            "source_url": f"{self.base_url}/fapi/v1/openInterest",
            "open_interest_contracts": quantity,
            "unit": "base-asset contract quantity",
            "source_timestamp": self._timestamp(timestamp),
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "verified_recent_open_interest" if recent else "stale_open_interest",
            "live_verified": recent,
        }

    def get_open_interest_history(self, symbol: str, period: str = "1h", limit: int = 30) -> dict:
        symbol = self._symbol(symbol)
        if period not in {"5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"}:
            raise ValueError("unsupported open-interest history period")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("open-interest history limit must be between 1 and 500")
        payload = self._request("/futures/data/openInterestHist", {
            "symbol": symbol, "period": period, "limit": limit,
        })
        if not isinstance(payload, list):
            raise ExchangeDataError("Binance Futures returned invalid open-interest history.")
        records = []
        for row in payload:
            if not isinstance(row, dict) or row.get("symbol") != symbol:
                continue
            quantity = self._finite(row.get("sumOpenInterest"))
            value = self._finite(row.get("sumOpenInterestValue"))
            timestamp = self._timestamp(row.get("timestamp"))
            if quantity is None or value is None or timestamp is None or quantity < 0 or value < 0:
                continue
            records.append({
                "sum_open_interest": quantity,
                "sum_open_interest_value": value,
                "timestamp": timestamp,
            })
        records.sort(key=lambda row: row["timestamp"])
        return {
            "exchange": self.exchange, "symbol": symbol, "source": self.source,
            "source_url": f"{self.base_url}/futures/data/openInterestHist",
            "period": period, "records": records, "record_count": len(records),
            "source_timestamp": records[-1]["timestamp"] if records else None,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "historical_open_interest" if records else "empty_open_interest_history",
            "history_window_days": 30, "gaps_expected": True,
        }

    def get_basis_history(self, symbol: str, period: str = "5m", limit: int = 30) -> dict:
        symbol = self._symbol(symbol)
        if period not in {"5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"}:
            raise ValueError("unsupported basis history period")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("basis history limit must be between 1 and 500")
        payload = self._request("/futures/data/basis", {
            "pair": symbol, "contractType": "PERPETUAL", "period": period, "limit": limit,
        })
        if not isinstance(payload, list):
            raise ExchangeDataError("Binance Futures returned invalid basis history.")
        records = []
        for row in payload:
            if not isinstance(row, dict) or row.get("pair") != symbol:
                continue
            timestamp = self._timestamp(row.get("timestamp"))
            basis = self._finite(row.get("basis"))
            basis_rate = self._finite(row.get("basisRate"))
            if timestamp is None or basis is None or basis_rate is None:
                continue
            records.append({
                "basis": basis, "basis_rate": basis_rate,
                "annualized_basis_rate": self._finite(row.get("annualizedBasisRate")),
                "futures_price": self._finite(row.get("futuresPrice")),
                "index_price": self._finite(row.get("indexPrice")),
                "timestamp": timestamp,
            })
        records.sort(key=lambda row: row["timestamp"])
        return {
            "exchange": self.exchange, "symbol": symbol, "source": self.source,
            "source_url": f"{self.base_url}/futures/data/basis",
            "period": period, "contract_type": "PERPETUAL",
            "records": records, "record_count": len(records),
            "source_timestamp": records[-1]["timestamp"] if records else None,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "historical_basis" if records else "empty_basis_history",
        }
