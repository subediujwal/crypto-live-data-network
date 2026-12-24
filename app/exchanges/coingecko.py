"""CoinGecko Demo API adapter for a searchable global crypto-asset directory.

The coin catalogue is metadata, not an exchange listing. Prices are aggregated
CoinGecko observations and must not be represented as exchange-specific trades.
"""
from __future__ import annotations

from datetime import datetime, timezone
import http.client
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


class CoinGeckoDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CoinGeckoAdapter:
    base_url = "https://api.coingecko.com/api/v3"
    source = "CoinGecko Demo API (aggregated market data)"

    def __init__(self, http_get=None, api_key: str | None = None, timeout_seconds: float = 12.0):
        self._http_get = http_get or self._default_http_get
        self._api_key = api_key if api_key is not None else os.getenv("COINGECKO_DEMO_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._catalogue = None
        self._catalogue_cached_at = 0.0
        self._catalogue_received_at: str | None = None
        self._price_cache: dict[str, tuple[float, dict]] = {}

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
        except (http.client.HTTPException, OSError) as exc:
            raise CoinGeckoDataError("CoinGecko response was interrupted or the network request failed.") from exc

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
        except (http.client.HTTPException, OSError) as exc:
            raise CoinGeckoDataError("CoinGecko response was interrupted before a complete payload was received.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CoinGeckoDataError("CoinGecko returned malformed JSON.") from exc

    def _get_catalogue(self) -> list[dict]:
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
            self._catalogue_received_at = datetime.now(timezone.utc).isoformat()
            return catalogue

    def get_directory(self, *, search: str = "", page: int = 1, limit: int = 50) -> dict:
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
        prices: dict[str, dict] = {}
        cache_ages: dict[str, float] = {}
        if ids:
            cached_ids = []
            now = time.monotonic()
            for coin_id in ids:
                cached = self._price_cache.get(coin_id)
                if cached and now - cached[0] < 60:
                    prices[coin_id] = cached[1]
                    cache_ages[coin_id] = round(now - cached[0], 3)
                else:
                    cached_ids.append(coin_id)
            # The markets endpoint supplies image, price, market cap, volume and
            # update timestamp in one request for up to 100 selected assets.
            for offset in range(0, len(cached_ids), 50):
                batch = cached_ids[offset:offset + 50]
                payload = self._json("/coins/markets", {
                    "vs_currency": "usd",
                    "ids": ",".join(batch),
                    "order": "market_cap_desc",
                    "per_page": len(batch),
                    "page": 1,
                    "sparkline": "false",
                    "price_change_percentage": "24h",
                })
                if not isinstance(payload, list):
                    raise CoinGeckoDataError("CoinGecko returned invalid market data.")
                fetched_at = datetime.now(timezone.utc).isoformat()
                requested = set(batch)
                for row in payload:
                    if not isinstance(row, dict) or row.get("id") not in requested:
                        continue
                    image_url = row.get("image")
                    parsed_image = urlparse(image_url) if isinstance(image_url, str) else None
                    if not parsed_image or parsed_image.scheme != "https" or parsed_image.hostname not in {
                        "coin-images.coingecko.com", "assets.coingecko.com"
                    }:
                        image_url = None
                    normalized = {
                        "usd": row.get("current_price"),
                        "usd_24h_change": row.get("price_change_percentage_24h"),
                        "market_cap_usd": row.get("market_cap"),
                        "volume_24h_usd": row.get("total_volume"),
                        "market_cap_rank": row.get("market_cap_rank"),
                        "image_url": image_url,
                        "last_updated": row.get("last_updated") if isinstance(row.get("last_updated"), str) else None,
                        "received_at": fetched_at,
                    }
                    prices[row["id"]] = normalized
                    cache_ages[row["id"]] = 0.0
                    self._price_cache[row["id"]] = (time.monotonic(), normalized)
                # Assets without a market row remain explicitly unavailable.
                for coin_id in batch:
                    if coin_id not in prices:
                        normalized = {
                            "usd": None, "usd_24h_change": None,
                            "market_cap_usd": None, "volume_24h_usd": None,
                            "market_cap_rank": None, "image_url": None,
                            "last_updated": None, "received_at": fetched_at,
                        }
                        prices[coin_id] = normalized
                        cache_ages[coin_id] = 0.0
                        self._price_cache[coin_id] = (time.monotonic(), normalized)
        rows = []
        for item in selected:
            market = prices.get(item["id"], {})
            has_price = market.get("usd") is not None
            rows.append({
                **item,
                "price_usd": market.get("usd"),
                "change_24h_pct": market.get("usd_24h_change"),
                "market_cap_usd": market.get("market_cap_usd"),
                "volume_24h_usd": market.get("volume_24h_usd"),
                "market_cap_rank": market.get("market_cap_rank"),
                "image_url": market.get("image_url"),
                "source_timestamp": market.get("last_updated"),
                "received_at": market.get("received_at"),
                "cache_age_seconds": cache_ages.get(item["id"]),
                "data_status": "aggregated_market_data" if has_price else "price_unavailable",
                "live_verified": False,
            })
        return {
            "schema_version": "1.0",
            "source": self.source,
            "source_url": f"{self.base_url}/coins/markets",
            "catalogue_source_url": f"{self.base_url}/coins/list",
            "catalogue_received_at": self._catalogue_received_at,
            "catalogue_cache_age_seconds": round(time.monotonic() - self._catalogue_cached_at, 3),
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
                "USD market data is aggregated and is not an exchange-specific latest trade.",
                "Missing prices, market caps, volumes and images remain null; they are never filled with zero.",
                "CoinGecko Demo API key, rate limits and monthly call quota apply.",
            ],
        }
