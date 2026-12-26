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

from app.exchanges.cooldown import RateLimitCooldown


class CoinPaprikaDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None,
                 retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class CoinPaprikaAdapter:
    base_url = "https://api.coinpaprika.com/v1"
    source = "CoinPaprika Free API (aggregated market data)"
    cache_seconds = 300

    def __init__(self, http_get=None, timeout_seconds: float = 12.0):
        self._http_get = http_get or self._default_http_get
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._cache: tuple[float, dict] | None = None
        self._cooldown = RateLimitCooldown()

    def _fetch(self, url: str) -> bytes:
        return self._cooldown.call(
            lambda: self._http_get(url, self.timeout_seconds),
            lambda wait: CoinPaprikaDataError(
                "CoinPaprika rate limit cooldown is active.", status_code=429, retry_after=wait),
        )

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
                retry_after=exc.headers.get("Retry-After"),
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
                payload = json.loads(self._fetch(url).decode("utf-8"))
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
