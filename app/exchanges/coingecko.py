"""CoinGecko Demo API adapter for a searchable global crypto-asset directory.

The coin catalogue is metadata, not an exchange listing. Prices are aggregated
CoinGecko observations and must not be represented as exchange-specific trades.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


from app.provider_data_use import guarded_transport

from app.provider_data_use import ProviderDataUseError, require_provider_clearance


class CoinGeckoDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CoinGeckoAdapter:
    base_url = "https://api.coingecko.com/api/v3"
    source = "CoinGecko Demo API (aggregated market data)"

    def __init__(self, http_get=None, api_key: str | None = None, timeout_seconds: float = 12.0):
        self._http_get = guarded_transport("coingecko", http_get or self._default_http_get, CoinGeckoDataError)
        self._api_key = api_key if api_key is not None else os.getenv("COINGECKO_DEMO_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._catalogue = None
        self._catalogue_cached_at = 0.0
        self._price_cache: dict[str, tuple[float, dict]] = {}
        self._top_market_cache: tuple[float, dict] | None = None

    def _default_http_get(self, url: str, timeout: float) -> bytes:
        request = Request(url, headers={
            "User-Agent": "CryptoLiveDataNetwork/0.2",
            "Accept": "application/json",
            "x-cg-demo-api-key": self._api_key,
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise CoinGeckoDataError(
                f"CoinGecko returned HTTP {exc.code}. Check the Demo API key and rate limits.",
                status_code=exc.code,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinGeckoDataError("Unable to reach CoinGecko public API.") from exc

    def _json(self, path: str, params: dict | None = None):
        if not self._api_key:
            raise CoinGeckoDataError(
                "A free CoinGecko Demo API key is required. Set COINGECKO_DEMO_API_KEY in the Render service environment."
            )
        query = urlencode(params or {})
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        import json
        try:
            return json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
        except CoinGeckoDataError:
            raise
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CoinGeckoDataError("CoinGecko returned malformed JSON.") from exc

    def _get_catalogue(self) -> list[dict]:
        try:
            require_provider_clearance("coingecko")
        except ProviderDataUseError as exc:
            raise CoinGeckoDataError(str(exc), status_code=451) from exc
        with self._lock:
            if self._catalogue is not None and time.monotonic() - self._catalogue_cached_at < 86400:
                return self._catalogue
            payload = self._json("/coins/list", {"include_platform": "false"})
            if not isinstance(payload, list):
                raise CoinGeckoDataError("CoinGecko returned an invalid coin catalogue.")
            catalogue = []
            seen = set()
            for item in payload:
                if not isinstance(item, dict):
                    continue
                coin_id, name, symbol = item.get("id"), item.get("name"), item.get("symbol")
                if not all(isinstance(v, str) and v.strip() for v in (coin_id, name, symbol)):
                    continue
                if coin_id in seen:
                    continue
                seen.add(coin_id)
                catalogue.append({"id": coin_id, "name": name, "symbol": symbol.upper()})
            catalogue.sort(key=lambda item: (item["name"].casefold(), item["id"]))
            self._catalogue = catalogue
            self._catalogue_cached_at = time.monotonic()
            return catalogue

    def get_top_market_cap(self, *, limit: int = 10) -> dict:
        """Return the ten largest crypto assets by CoinGecko market-cap rank.

        Values are aggregated provider observations, not exchange-specific trades.
        Successful results are cached briefly to protect the free API quota.
        """
        try:
            require_provider_clearance("coingecko")
        except ProviderDataUseError as exc:
            raise CoinGeckoDataError(str(exc), status_code=451) from exc
        if limit != 10:
            raise ValueError("limit must be exactly 10")
        now = time.monotonic()
        with self._lock:
            if self._top_market_cache is not None and now - self._top_market_cache[0] < 60:
                cached = self._top_market_cache[1]
                return {**cached, "cache_status": "cached",
                        "cache_age_seconds": round(now - self._top_market_cache[0], 2)}
            payload = self._json("/coins/markets", {
                "vs_currency": "usd",
                "order": "market_cap_desc",
                "per_page": 10,
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            })
            if not isinstance(payload, list) or len(payload) != 10:
                raise CoinGeckoDataError("CoinGecko returned an incomplete top-ten market-cap response.")
            received_at = datetime.now(timezone.utc).isoformat()
            rows = []
            for item in payload:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    raise CoinGeckoDataError("CoinGecko returned an invalid top-ten asset row.")
                rows.append({
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "symbol": item.get("symbol", "").upper(),
                    "market_cap_rank": item.get("market_cap_rank"),
                    "price_usd": item.get("current_price"),
                    "market_cap_usd": item.get("market_cap"),
                    "volume_24h_usd": item.get("total_volume"),
                    "change_24h_pct": item.get("price_change_percentage_24h"),
                    "source_timestamp": item.get("last_updated"),
                    "received_at": received_at,
                    "data_status": "aggregated_market_data",
                    "live_verified": False,
                })
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": f"{self.base_url}/coins/markets",
                "sort": "market_cap_desc",
                "quote_currency": "USD",
                "limit": 10,
                "received_at": received_at,
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "data_status": "aggregated_not_exchange_specific",
                "live_verified": False,
                "coins": rows,
                "limitations": [
                    "Rank and market capitalization are CoinGecko aggregated market-data observations.",
                    "Values are not exchange-specific prices or executable liquidity.",
                    "Provider last_updated is distinct from service received_at.",
                    "CoinGecko Demo API key, rate limits and monthly call quota apply.",
                ],
            }
            self._top_market_cache = (time.monotonic(), result)
            return result

    def get_directory(self, *, search: str = "", page: int = 1, limit: int = 50) -> dict:
        try:
            require_provider_clearance("coingecko")
        except ProviderDataUseError as exc:
            raise CoinGeckoDataError(str(exc), status_code=451) from exc
        if not isinstance(page, int) or page < 1:
            raise ValueError("page must be at least 1")
        if not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if not isinstance(search, str) or len(search) > 100:
            raise ValueError("search must be 100 characters or fewer")
        catalogue = self._get_catalogue()
        term = search.strip().casefold()
        matches = catalogue if not term else [
            item for item in catalogue
            if term in item["name"].casefold()
            or term in item["symbol"].casefold()
            or term in item["id"].casefold()
        ]
        total = len(matches)
        start = (page - 1) * limit
        selected = matches[start:start + limit]
        ids = [item["id"] for item in selected]
        prices = {}
        if ids:
            cached_ids = []
            now = time.monotonic()
            for coin_id in ids:
                cached = self._price_cache.get(coin_id)
                if cached and now - cached[0] < 60:
                    prices[coin_id] = cached[1]
                else:
                    cached_ids.append(coin_id)
            # CoinGecko's simple-price endpoint accepts batches; keep each request small.
            for offset in range(0, len(cached_ids), 50):
                batch = cached_ids[offset:offset + 50]
                payload = self._json("/simple/price", {
                    "ids": ",".join(batch), "vs_currencies": "usd",
                    "include_24hr_change": "true", "include_last_updated_at": "true",
                })
                if not isinstance(payload, dict):
                    raise CoinGeckoDataError("CoinGecko returned invalid price data.")
                fetched_at = datetime.now(timezone.utc).isoformat()
                for coin_id in batch:
                    row = payload.get(coin_id, {})
                    normalized = {
                        "usd": row.get("usd") if isinstance(row, dict) else None,
                        "usd_24h_change": row.get("usd_24h_change") if isinstance(row, dict) else None,
                        "last_updated_at": row.get("last_updated_at") if isinstance(row, dict) else None,
                        "received_at": fetched_at,
                    }
                    prices[coin_id] = normalized
                    self._price_cache[coin_id] = (time.monotonic(), normalized)
        rows = []
        for item in selected:
            price = prices.get(item["id"], {})
            rows.append({
                **item,
                "price_usd": price.get("usd"),
                "change_24h_pct": price.get("usd_24h_change"),
                "source_timestamp": (
                    datetime.fromtimestamp(price["last_updated_at"], timezone.utc).isoformat()
                    if isinstance(price.get("last_updated_at"), (int, float)) and price["last_updated_at"] > 0
                    else None
                ),
                "received_at": price.get("received_at"),
                "data_status": "aggregated_price" if price.get("usd") is not None else "price_unavailable",
                "live_verified": False,
            })
        return {
            "schema_version": "1.0",
            "source": self.source,
            "source_url": f"{self.base_url}/coins/list",
            "catalogue_received_at": datetime.now(timezone.utc).isoformat(),
            "catalogue_count": len(catalogue),
            "search": search,
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (total + limit - 1) // limit,
            "price_data_status": "aggregated_not_exchange_specific",
            "live_verified": False,
            "coins": rows,
            "limitations": [
                "CoinGecko catalogue entries are assets, not proof of an active tradable market.",
                "USD prices are aggregated observations, not exchange-specific latest trades.",
                "CoinGecko Demo API key, rate limits and monthly call quota apply.",
            ],
        }
