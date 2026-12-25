"""CoinPaprika free public ticker adapter for top market-cap assets.

The free endpoint requires no API key. Values are aggregated provider data,
not exchange-specific trades. The current Free tier updates within 10 minutes
and is subject to the provider's personal-use terms and attribution.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class CoinPaprikaDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CoinPaprikaAdapter:
    base_url = "https://api.coinpaprika.com/v1"
    source = "CoinPaprika Free API (aggregated market data)"
    cache_seconds = 300
    movers_max_age_seconds = 15 * 60
    stablecoin_symbols = {
        "USDT", "USDC", "DAI", "FDUSD", "USDE", "USDS", "TUSD", "USDP",
        "PYUSD", "USD1", "USDD", "FRAX", "LUSD", "GUSD", "CRVUSD",
        "SUSD", "USDX", "USDX", "USTC", "UST", "EURS", "EURC",
    }

    def __init__(self, http_get=None, timeout_seconds: float = 12.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._cache: tuple[float, dict] | None = None
        self._movers_cache: tuple[float, dict] | None = None

    @staticmethod
    def _default_http_get(url: str, timeout: float) -> bytes:
        request = Request(url, headers={
            "User-Agent": "CryptoLiveDataNetwork/0.6",
            "Accept": "application/json",
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise CoinPaprikaDataError(
                f"CoinPaprika returned HTTP {exc.code}.",
                status_code=exc.code,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinPaprikaDataError("Unable to reach CoinPaprika public API.") from exc

    @staticmethod
    def _optional_finite_number(value):
        """Normalize an optional provider number; malformed/non-finite values stay unknown."""
        if value is None or isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    @staticmethod
    def _source_timestamp(value) -> str | None:
        """Convert a provider Unix timestamp safely; invalid values remain unknown."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            seconds = float(value)
            if not math.isfinite(seconds) or seconds <= 0:
                return None
            return datetime.fromtimestamp(seconds, timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return None

    def get_top_market_cap(self, *, limit: int = 100) -> dict:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 10 <= limit <= 100:
            raise ValueError("limit must be between 10 and 100")
        now = time.monotonic()
        with self._lock:
            if self._cache and now - self._cache[0] < self.cache_seconds:
                cached_at, cached = self._cache
                age = now - cached_at
                return {**cached, "cache_status": "cached",
                        "cache_age_seconds": round(age, 2)}

            url = f"{self.base_url}/tickers?quotes=USD"
            try:
                payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
            except CoinPaprikaDataError:
                raise
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise CoinPaprikaDataError("CoinPaprika returned malformed JSON.") from exc
            if not isinstance(payload, list):
                raise CoinPaprikaDataError("CoinPaprika returned an invalid ticker list.")

            candidates = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                quote = item.get("quotes", {}).get("USD") if isinstance(item.get("quotes"), dict) else None
                if not isinstance(quote, dict):
                    continue
                market_cap = quote.get("market_cap")
                price = quote.get("price")
                valid_market_cap = (
                    isinstance(market_cap, (int, float))
                    and not isinstance(market_cap, bool)
                    and math.isfinite(market_cap) and market_cap > 0
                )
                valid_price = (
                    isinstance(price, (int, float))
                    and not isinstance(price, bool)
                    and math.isfinite(price) and price > 0
                )
                if not all(isinstance(item.get(k), str) and item[k].strip()
                           for k in ("id", "name", "symbol")):
                    continue
                # Keep a valid named asset even when one quote field is absent.
                # Known market caps rank first; provider rank is only a fallback
                # for assets whose market cap is unavailable (never fabricated).
                provider_rank = item.get("rank")
                if not isinstance(provider_rank, int) or isinstance(provider_rank, bool) or provider_rank < 1:
                    provider_rank = 10**9
                candidates.append((
                    float(market_cap) if valid_market_cap else None,
                    item,
                    quote,
                    float(price) if valid_price else None,
                    provider_rank,
                ))

            candidates.sort(key=lambda row: (
                row[0] is None,
                -(row[0] or 0),
                row[4],
            ))
            selected = candidates[:limit]
            if len(selected) != limit:
                raise CoinPaprikaDataError(
                    f"CoinPaprika returned fewer than {limit} valid market-cap-ranked assets."
                )

            received_at = datetime.now(timezone.utc).isoformat()
            rows = []
            for index, (market_cap, item, quote, price, _provider_rank) in enumerate(selected, start=1):
                source_timestamp = self._source_timestamp(item.get("last_updated"))
                volume = self._optional_finite_number(quote.get("volume_24h"))
                change = self._optional_finite_number(quote.get("percent_change_24h"))
                missing_fields = [
                    field for field, value in (
                        ("price", price), ("market_cap", market_cap),
                        ("volume_24h", volume), ("change_24h", change),
                    ) if value is None
                ]
                rows.append({
                    "id": item["id"],
                    "name": item["name"],
                    "symbol": item["symbol"].upper(),
                    "market_cap_rank": index,
                    "provider_rank": item.get("rank"),
                    "price_usd": price,
                    "market_cap_usd": market_cap,
                    "volume_24h_usd": volume,
                    "change_24h_pct": change,
                    "source_timestamp": source_timestamp,
                    "received_at": received_at,
                    "data_status": "aggregated_market_data" if not missing_fields else "partial_market_data",
                    "missing_fields": missing_fields,
                    "live_verified": False,
                })

            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": url,
                "sort": "market_cap_desc",
                "quote_currency": "USD",
                "limit": limit,
                "received_at": received_at,
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "data_status": "aggregated_not_exchange_specific",
                "live_verified": False,
                "coins": rows,
                "limitations": [
                    "CoinPaprika Free-tier data updates within 10 minutes; use each row source_timestamp to assess actual freshness.",
                    "Free access is limited to 2,000 assets and 20,000 requests per month per IP.",
                    "Free API access is for personal use; attribution is required.",
                    "Aggregated prices and market capitalization are not exchange-specific trades or executable liquidity.",
                    "A valid named asset remains in the directory when its individual price or market cap is unavailable; missing values are null.",
                    "Provider last_updated is distinct from service received_at.",
                ],
            }
            self._cache = (time.monotonic(), result)
            return result


    def get_top_market_movers(self) -> dict:
        """Return source-fresh top 10 gainers/losers from CoinPaprika's returned universe."""
        now_mono = time.monotonic()
        with self._lock:
            if self._movers_cache and now_mono - self._movers_cache[0] < self.cache_seconds:
                cached_at, cached = self._movers_cache
                return {
                    **cached,
                    "cache_status": "cached",
                    "cache_age_seconds": round(now_mono - cached_at, 2),
                }

            url = f"{self.base_url}/tickers?quotes=USD"
            try:
                payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
            except CoinPaprikaDataError:
                raise
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise CoinPaprikaDataError("CoinPaprika returned malformed JSON.") from exc
            if not isinstance(payload, list):
                raise CoinPaprikaDataError("CoinPaprika returned an invalid ticker list.")

            now = datetime.now(timezone.utc)
            now_epoch = now.timestamp()
            received_at = now.isoformat()
            seen_ids = set()
            raw_rows = []
            excluded = {
                "duplicate_id": 0, "stablecoin": 0, "ambiguous_symbol": 0,
                "missing_or_invalid": 0, "stale_or_unknown_timestamp": 0,
            }
            for item in payload:
                if not isinstance(item, dict):
                    excluded["missing_or_invalid"] += 1
                    continue
                coin_id, name, symbol = item.get("id"), item.get("name"), item.get("symbol")
                if not all(isinstance(value, str) and value.strip() for value in (coin_id, name, symbol)):
                    excluded["missing_or_invalid"] += 1
                    continue
                coin_id = coin_id.strip()
                symbol = symbol.strip().upper()
                if coin_id in seen_ids:
                    excluded["duplicate_id"] += 1
                    continue
                seen_ids.add(coin_id)
                if symbol in self.stablecoin_symbols:
                    excluded["stablecoin"] += 1
                    continue
                quotes = item.get("quotes")
                quote = quotes.get("USD") if isinstance(quotes, dict) else None
                if not isinstance(quote, dict):
                    excluded["missing_or_invalid"] += 1
                    continue
                price = self._optional_finite_number(quote.get("price"))
                change = self._optional_finite_number(quote.get("percent_change_24h"))
                if price is None or price <= 0 or change is None:
                    excluded["missing_or_invalid"] += 1
                    continue
                source_timestamp = self._source_timestamp(item.get("last_updated"))
                if source_timestamp is None:
                    excluded["stale_or_unknown_timestamp"] += 1
                    continue
                age_seconds = now_epoch - datetime.fromisoformat(source_timestamp).timestamp()
                if age_seconds < -120 or age_seconds > self.movers_max_age_seconds:
                    excluded["stale_or_unknown_timestamp"] += 1
                    continue
                market_cap = self._optional_finite_number(quote.get("market_cap"))
                provider_rank = item.get("rank")
                if not isinstance(provider_rank, int) or isinstance(provider_rank, bool) or provider_rank < 1:
                    provider_rank = None
                raw_rows.append({
                    "id": coin_id, "name": name.strip(), "symbol": symbol,
                    "price_usd": price, "market_cap_usd": market_cap,
                    "change_24h_pct": change, "source_timestamp": source_timestamp,
                    "provider_rank": provider_rank,
                    "freshness": "fresh", "live_verified": False,
                })

            symbol_counts = {}
            for row in raw_rows:
                symbol_counts[row["symbol"]] = symbol_counts.get(row["symbol"], 0) + 1
            unique_rows = []
            for row in raw_rows:
                if symbol_counts[row["symbol"]] > 1:
                    excluded["ambiguous_symbol"] += 1
                    continue
                unique_rows.append(row)

            def rank_key(row):
                # Resolve equal percentage moves consistently without relying on input order.
                return (-((row["market_cap_usd"] or 0)), row["symbol"], row["id"])

            gainers = sorted(
                (row for row in unique_rows if row["change_24h_pct"] > 0),
                key=lambda row: (-row["change_24h_pct"], *rank_key(row)),
            )[:10]
            losers = sorted(
                (row for row in unique_rows if row["change_24h_pct"] < 0),
                key=lambda row: (row["change_24h_pct"], *rank_key(row)),
            )[:10]
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": url,
                "generated_at": received_at,
                "received_at": received_at,
                "quote_currency": "USD",
                "change_metric": "CoinPaprika percent_change_24h (provider-reported rolling 24-hour percentage)",
                "universe": "All assets returned by the CoinPaprika Free tickers endpoint (provider coverage limit applies)",
                "universe_count": len(payload),
                "eligible_asset_count": len(unique_rows),
                "excluded_counts": excluded,
                "max_source_age_seconds": self.movers_max_age_seconds,
                "gainers": gainers,
                "losers": losers,
                "data_status": "aggregated_not_exchange_specific",
                "live_verified": False,
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "limitations": [
                    "Rankings cover only the assets returned by CoinPaprika's public tickers endpoint, not every cryptocurrency or every exchange market.",
                    "Stablecoin symbols, duplicate IDs, ambiguous duplicate symbols, missing/invalid prices or changes, and timestamps older than 15 minutes or over 2 minutes in the future are excluded.",
                    "The 24-hour percentage is the provider-reported rolling metric; it is not recalculated from exchange candles.",
                    "Prices and changes are aggregated provider observations, not exchange-specific trades, executable liquidity or live-verified quotes.",
                    "CoinPaprika Free API access is for personal use and requires attribution.",
                ],
            }
            self._movers_cache = (time.monotonic(), result)
            return result
