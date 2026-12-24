"""CoinGecko Demo API adapter for a searchable global crypto-asset directory.

The coin catalogue is metadata, not an exchange listing. Prices are aggregated
CoinGecko observations and must not be represented as exchange-specific trades.
"""
from __future__ import annotations

from datetime import datetime, timezone
import http.client
import math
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
        self._global_lock = threading.Lock()
        self._global_cache: tuple[float, dict] | None = None
        self._rankings_lock = threading.Lock()
        self._rankings_cache: tuple[float, dict] | None = None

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

    def get_directory(
        self, *, search: str = "", page: int = 1, limit: int = 50,
        ids: list[str] | None = None,
    ) -> dict:
        if not isinstance(page, int) or page < 1:
            raise ValueError("page must be at least 1")
        if not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if not isinstance(search, str) or len(search) > 100:
            raise ValueError("search must be 100 characters or fewer")
        catalogue = self._get_catalogue()
        requested_ids = []
        missing_ids = []
        if ids is not None:
            if search.strip():
                raise ValueError("ids cannot be combined with search.")
            if not isinstance(ids, list) or not 1 <= len(ids) <= 50:
                raise ValueError("ids must contain between 1 and 50 CoinGecko IDs.")
            for coin_id in ids:
                if not isinstance(coin_id, str) or not coin_id or len(coin_id) > 100 or not all(
                    character.isalnum() or character == "-" for character in coin_id
                ):
                    raise ValueError("ids contains an invalid CoinGecko ID.")
            if len(set(ids)) != len(ids):
                raise ValueError("ids must not contain duplicates.")
            requested_ids = list(ids)
            catalogue_by_id = {item["id"]: item for item in catalogue}
            selected = [catalogue_by_id[coin_id] for coin_id in requested_ids if coin_id in catalogue_by_id]
            missing_ids = [coin_id for coin_id in requested_ids if coin_id not in catalogue_by_id]
            total = len(selected)
            page = 1
            limit = max(1, len(requested_ids))
        else:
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
            "requested_ids": requested_ids,
            "missing_ids": missing_ids,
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


    def get_global_market(self) -> dict:
        with self._global_lock:
            now = time.monotonic()
            if self._global_cache and now - self._global_cache[0] < 60:
                cached = self._global_cache[1]
                return {**cached, "cache_age_seconds": round(now - self._global_cache[0], 3)}
            payload = self._json("/global")
            data = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(data, dict):
                raise CoinGeckoDataError("CoinGecko returned an invalid global market snapshot.")

            def optional_number(value, *, allow_negative: bool = False):
                if value is None or isinstance(value, bool):
                    return None
                try:
                    number = float(value)
                except (TypeError, ValueError, OverflowError):
                    return None
                if not math.isfinite(number) or (not allow_negative and number < 0):
                    return None
                return number

            updated_at = data.get("updated_at")
            source_timestamp = None
            if isinstance(updated_at, int) and not isinstance(updated_at, bool) and updated_at > 0:
                try:
                    source_timestamp = datetime.fromtimestamp(updated_at, timezone.utc).isoformat()
                except (OverflowError, OSError, ValueError):
                    source_timestamp = None
            fear_greed = data.get("fear_and_greed_index")
            fear_greed = fear_greed if isinstance(fear_greed, dict) else {}
            received_at = datetime.now(timezone.utc).isoformat()
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": f"{self.base_url}/global",
                "market_cap_usd": optional_number((data.get("total_market_cap") or {}).get("usd") if isinstance(data.get("total_market_cap"), dict) else None),
                "volume_24h_usd": optional_number((data.get("total_volume") or {}).get("usd") if isinstance(data.get("total_volume"), dict) else None),
                "btc_dominance_pct": optional_number((data.get("market_cap_percentage") or {}).get("btc") if isinstance(data.get("market_cap_percentage"), dict) else None),
                "eth_dominance_pct": optional_number((data.get("market_cap_percentage") or {}).get("eth") if isinstance(data.get("market_cap_percentage"), dict) else None),
                "market_cap_change_24h_pct": optional_number(data.get("market_cap_change_percentage_24h_usd"), allow_negative=True),
                "active_cryptocurrencies": data.get("active_cryptocurrencies") if isinstance(data.get("active_cryptocurrencies"), int) else None,
                "markets": data.get("markets") if isinstance(data.get("markets"), int) else None,
                "fear_greed_value": fear_greed.get("value") if isinstance(fear_greed.get("value"), int) else None,
                "fear_greed_sentiment": fear_greed.get("sentiment") if isinstance(fear_greed.get("sentiment"), str) else None,
                "source_timestamp": source_timestamp,
                "received_at": received_at,
                "cache_age_seconds": 0.0,
                "data_status": "aggregated_global_snapshot",
                "live_verified": False,
                "limitations": ["CoinGecko global statistics are aggregated provider snapshots, not exchange-specific trade data."],
            }
            self._global_cache = (time.monotonic(), result)
            return result


    def get_market_rankings(self) -> dict:
        with self._rankings_lock:
            now = time.monotonic()
            if self._rankings_cache and now - self._rankings_cache[0] < 60:
                cached = self._rankings_cache[1]
                return {**cached, "cache_age_seconds": round(now - self._rankings_cache[0], 3)}
            payload = self._json("/coins/markets", {
                "vs_currency": "usd",
                "order": "market_cap_desc",
                "per_page": 100,
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            })
            if not isinstance(payload, list):
                raise CoinGeckoDataError("CoinGecko returned invalid market ranking data.")

            def number(value):
                if value is None or isinstance(value, bool):
                    return None
                try:
                    result = float(value)
                except (TypeError, ValueError, OverflowError):
                    return None
                return result if math.isfinite(result) and result >= 0 else None

            rows = []
            for item in payload:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    continue
                image_url = item.get("image")
                parsed = urlparse(image_url) if isinstance(image_url, str) else None
                if not parsed or parsed.scheme != "https" or parsed.hostname not in {
                    "coin-images.coingecko.com", "assets.coingecko.com"
                }:
                    image_url = None
                change = item.get("price_change_percentage_24h")
                try:
                    change = float(change) if change is not None and not isinstance(change, bool) else None
                except (TypeError, ValueError, OverflowError):
                    change = None
                if change is not None and not math.isfinite(change):
                    change = None
                rows.append({
                    "id": item["id"],
                    "name": item.get("name") if isinstance(item.get("name"), str) else item["id"],
                    "symbol": item.get("symbol") if isinstance(item.get("symbol"), str) else "",
                    "image_url": image_url,
                    "price_usd": number(item.get("current_price")),
                    "change_24h_pct": change,
                    "market_cap_usd": number(item.get("market_cap")),
                    "volume_24h_usd": number(item.get("total_volume")),
                    "market_cap_rank": item.get("market_cap_rank") if isinstance(item.get("market_cap_rank"), int) and not isinstance(item.get("market_cap_rank"), bool) else None,
                    "source_timestamp": item.get("last_updated") if isinstance(item.get("last_updated"), str) else None,
                })
            received_at = datetime.now(timezone.utc).isoformat()
            source_times = [row["source_timestamp"] for row in rows if row["source_timestamp"]]
            top_volume = sorted(
                (row for row in rows if row["volume_24h_usd"] is not None),
                key=lambda row: row["volume_24h_usd"], reverse=True
            )[:10]
            top_gainers = sorted(
                (row for row in rows if row["change_24h_pct"] is not None and row["change_24h_pct"] > 0),
                key=lambda row: row["change_24h_pct"], reverse=True
            )[:10]
            top_losers = sorted(
                (row for row in rows if row["change_24h_pct"] is not None and row["change_24h_pct"] < 0),
                key=lambda row: row["change_24h_pct"]
            )[:10]
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": f"{self.base_url}/coins/markets",
                "received_at": received_at,
                "source_timestamp": max(source_times) if source_times else None,
                "cache_age_seconds": 0.0,
                "universe_scope": "Top 100 assets by CoinGecko market-cap order; not the complete asset universe.",
                "universe_count": len(rows),
                "top_volume": top_volume,
                "top_gainers": top_gainers,
                "top_losers": top_losers,
                "data_status": "aggregated_market_rankings",
                "live_verified": False,
                "limitations": [
                    "Rankings cover only the first 100 assets returned by market-cap order.",
                    "Gainers and losers are sorted from the 24-hour percentage field in that limited universe, not the provider's global top-movers endpoint.",
                    "All values are aggregated CoinGecko market data, not exchange-specific trades.",
                ],
            }
            self._rankings_cache = (time.monotonic(), result)
            return result
