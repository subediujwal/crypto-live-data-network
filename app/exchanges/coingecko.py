"""CoinGecko public API adapter for an attributed, non-commercial global asset directory.

CoinGecko data is aggregated market data, not exchange-specific trade evidence.
The adapter caches the catalogue for 24 hours and market/profile responses briefly,
honors provider rate limits, and never labels aggregated observations as live trades.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import os
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CoinGeckoDataError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: str | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class CoinGeckoAdapter:
    base_url = "https://api.coingecko.com/api/v3"
    catalogue_ttl_seconds = 86_400
    market_ttl_seconds = 60
    directory_ttl_seconds = 60
    profile_ttl_seconds = 900
    ohlc_ttl_seconds = 3_600
    search_result_limit = 20

    def __init__(
        self,
        http_get=None,
        api_key: str | None = None,
        timeout_seconds: float = 12.0,
        sleeper=None,
    ):
        self._http_get = http_get or self._default_http_get
        self._uses_default_http = http_get is None
        self._api_key = api_key if api_key is not None else os.getenv("COINGECKO_DEMO_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self._sleep = sleeper or time.sleep

        self._catalogue_lock = threading.Lock()
        self._catalogue: list[dict] | None = None
        self._catalogue_cached_at = 0.0
        self._catalogue_received_at: str | None = None

        self._request_gate_lock = threading.Lock()
        self._last_request_started = 0.0
        self._cooldown_until = 0.0

        self._market_cache: dict[str, tuple[float, dict]] = {}
        self._directory_cache: dict[tuple[str, int, int], tuple[float, dict]] = {}
        self._top_market_cache: dict[int, tuple[float, dict]] = {}
        self._profile_cache: dict[str, tuple[float, dict]] = {}
        self._ohlc_cache: dict[str, tuple[float, dict]] = {}

    @property
    def source(self) -> str:
        return "CoinGecko Demo API" if self._api_key else "CoinGecko public API (keyless shared rate limit)"

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _number(value):
        if isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    def _default_http_get(self, url: str, timeout: float) -> bytes:
        headers = {
            "User-Agent": "CryptoLiveDataNetwork/0.3 (non-commercial research; powered-by-coingecko)",
            "Accept": "application/json",
        }
        if self._api_key:
            headers["x-cg-demo-api-key"] = self._api_key
        request = Request(url, headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            raise CoinGeckoDataError(
                f"CoinGecko returned HTTP {exc.code}. Check API availability and rate limits.",
                status_code=exc.code,
                retry_after=retry_after,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinGeckoDataError("Unable to reach the CoinGecko public API.") from exc

    def _json(self, path: str, params: dict | None = None):
        query = urlencode(params or {})
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")

        if self._uses_default_http:
            with self._request_gate_lock:
                now = time.monotonic()
                if now < self._cooldown_until:
                    retry_after = str(max(1, int(self._cooldown_until - now)))
                    raise CoinGeckoDataError(
                        "CoinGecko request is in provider rate-limit cooldown.",
                        status_code=429,
                        retry_after=retry_after,
                    )
                min_interval = 6.1 if path == "/coins/list" else (0.65 if self._api_key else 2.1)
                wait = min_interval - (now - self._last_request_started)
                if wait > 0:
                    self._sleep(wait)
                self._last_request_started = time.monotonic()
                try:
                    raw = self._http_get(url, self.timeout_seconds)
                except CoinGeckoDataError as exc:
                    if exc.status_code == 429:
                        try:
                            cooldown = max(1, min(900, int(exc.retry_after))) if exc.retry_after else 60
                        except (TypeError, ValueError):
                            cooldown = 60
                        self._cooldown_until = time.monotonic() + cooldown
                    raise
        else:
            raw = self._http_get(url, self.timeout_seconds)

        try:
            return json.loads(raw.decode("utf-8"))
        except (AttributeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CoinGeckoDataError("CoinGecko returned malformed JSON.") from exc

    def _get_catalogue(self) -> list[dict]:
        with self._catalogue_lock:
            now = time.monotonic()
            if self._catalogue is not None and now - self._catalogue_cached_at < self.catalogue_ttl_seconds:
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
                if not all(isinstance(value, str) and value.strip() for value in (coin_id, name, symbol)):
                    continue
                normalized_id = coin_id.strip().lower()
                if normalized_id in seen:
                    continue
                seen.add(normalized_id)
                catalogue.append({
                    "id": normalized_id,
                    "slug": normalized_id,
                    "name": name.strip(),
                    "symbol": symbol.strip().upper(),
                })
            catalogue.sort(key=lambda item: (item["name"].casefold(), item["id"]))
            self._catalogue = catalogue
            self._catalogue_cached_at = time.monotonic()
            self._catalogue_received_at = self._utc_now()
            return self._catalogue

    def _get_market_rows(self, ids: list[str]) -> tuple[dict[str, dict], str | None]:
        now = time.monotonic()
        market_rows: dict[str, dict] = {}
        missing = []
        for coin_id in ids:
            cached = self._market_cache.get(coin_id)
            if cached and now - cached[0] < self.market_ttl_seconds:
                market_rows[coin_id] = cached[1]
            else:
                missing.append(coin_id)

        if not missing:
            return market_rows, None

        try:
            payload = self._json("/coins/markets", {
                "vs_currency": "usd",
                "ids": ",".join(missing[:100]),
                "order": "market_cap_desc",
                "per_page": min(100, len(missing)),
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "24h",
            })
            if not isinstance(payload, list):
                raise CoinGeckoDataError("CoinGecko returned invalid market data.")
            received_at = self._utc_now()
            for item in payload:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    continue
                normalized = {
                    "market_cap_rank": item.get("market_cap_rank"),
                    "price_usd": self._number(item.get("current_price")),
                    "market_cap_usd": self._number(item.get("market_cap")),
                    "volume_24h_usd": self._number(item.get("total_volume")),
                    "change_24h_pct": self._number(item.get("price_change_percentage_24h")),
                    "source_timestamp": item.get("last_updated"),
                    "received_at": received_at,
                }
                market_rows[item["id"]] = normalized
                self._market_cache[item["id"]] = (time.monotonic(), normalized)
            for coin_id in missing:
                market_rows.setdefault(coin_id, {})
            return market_rows, None
        except CoinGeckoDataError as exc:
            for coin_id in missing:
                market_rows.setdefault(coin_id, {})
            return market_rows, (str(exc) + (f" Retry after {exc.retry_after} seconds." if exc.retry_after else ""))

    def get_directory(self, *, search: str = "", page: int = 1, limit: int = 50) -> dict:
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ValueError("page must be at least 1")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if not isinstance(search, str) or len(search) > 100:
            raise ValueError("search must be 100 characters or fewer")

        term = search.strip().casefold()
        cache_key = (term, page, limit)
        cached = self._directory_cache.get(cache_key)
        now = time.monotonic()
        if cached and now - cached[0] < self.directory_ttl_seconds:
            return {**cached[1], "cache_status": "cached", "cache_age_seconds": round(now - cached[0], 2)}

        catalogue = self._get_catalogue()
        matches = catalogue if not term else [
            item for item in catalogue
            if term in item["name"].casefold()
            or term in item["symbol"].casefold()
            or term in item["id"].casefold()
        ]
        total = len(matches)
        search_limited = bool(term and total > self.search_result_limit)
        if term:
            selected = matches[:self.search_result_limit]
            result_page = 1
            pages = 1
        else:
            start = (page - 1) * limit
            selected = matches[start:start + limit]
            result_page = page
            pages = (total + limit - 1) // limit

        ids = [item["id"] for item in selected]
        market_rows, market_error = self._get_market_rows(ids)
        received_at = self._utc_now()
        rows = []
        for item in selected:
            market = market_rows.get(item["id"], {})
            missing_fields = [
                field for field, value in (
                    ("price_usd", market.get("price_usd")),
                    ("market_cap_usd", market.get("market_cap_usd")),
                    ("volume_24h_usd", market.get("volume_24h_usd")),
                    ("change_24h_pct", market.get("change_24h_pct")),
                ) if value is None
            ]
            rows.append({
                **item,
                "market_cap_rank": market.get("market_cap_rank"),
                "provider_rank": market.get("market_cap_rank"),
                "price_usd": market.get("price_usd"),
                "market_cap_usd": market.get("market_cap_usd"),
                "volume_24h_usd": market.get("volume_24h_usd"),
                "change_24h_pct": market.get("change_24h_pct"),
                "source_timestamp": market.get("source_timestamp"),
                "received_at": market.get("received_at") or received_at,
                "data_status": "aggregated_market_data" if not missing_fields else "catalogue_only_or_partial_market_data",
                "missing_fields": missing_fields,
                "live_verified": False,
            })

        missing_market_rows = [row for row in rows if row["missing_fields"]]
        if market_error:
            price_data_status = "unavailable" if all(row["price_usd"] is None for row in rows) else "partial"
            price_data_error = market_error
        elif missing_market_rows:
            price_data_status = "partial"
            price_data_error = "CoinGecko did not return complete market fields for every asset in this page."
        else:
            price_data_status = "aggregated_not_exchange_specific"
            price_data_error = None

        result = {
            "schema_version": "1.0",
            "source": self.source,
            "attribution": "Data provided by CoinGecko",
            "attribution_url": "https://www.coingecko.com/en/api",
            "source_url": f"{self.base_url}/coins/list",
            "catalogue_received_at": self._catalogue_received_at,
            "catalogue_count": len(catalogue),
            "search": search,
            "page": result_page,
            "limit": self.search_result_limit if term else limit,
            "total": total,
            "pages": pages,
            "search_limited": search_limited,
            "search_result_limit": self.search_result_limit,
            "price_data_status": price_data_status,
            "price_data_error": price_data_error,
            "rows_with_missing_market_fields": len(missing_market_rows),
            "received_at": received_at,
            "live_verified": False,
            "coins": rows,
            "limitations": [
                "Powered by CoinGecko; public display must retain prominent attribution.",
                "Catalogue entries are assets, not proof of an active tradable market.",
                "USD prices, market caps and volume are aggregated observations, not exchange-specific trades or executable liquidity.",
                "Provider last_updated is distinct from service received_at; missing fields remain unavailable.",
                "Free public API rate limits apply; the catalogue is cached for 24 hours and market responses briefly.",
            ],
        }
        self._directory_cache[cache_key] = (time.monotonic(), result)
        return {**result, "cache_status": "fresh", "cache_age_seconds": 0}

    def get_top_market_cap(self, *, limit: int = 100) -> dict:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        now = time.monotonic()
        cached = self._top_market_cache.get(limit)
        if cached and now - cached[0] < self.market_ttl_seconds:
            return {**cached[1], "cache_status": "cached", "cache_age_seconds": round(now - cached[0], 2)}

        payload = self._json("/coins/markets", {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": limit,
            "page": 1,
            "sparkline": "false",
            "price_change_percentage": "24h",
        })
        if not isinstance(payload, list) or len(payload) < limit:
            raise CoinGeckoDataError("CoinGecko returned an incomplete market-cap response.")
        received_at = self._utc_now()
        rows = []
        for item in payload:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("id"), str)
                or not item.get("id").strip()
                or not isinstance(item.get("name"), str)
                or not item.get("name").strip()
                or not isinstance(item.get("symbol"), str)
                or not item.get("symbol").strip()
            ):
                continue
            row = {
                "id": item["id"].strip().lower(),
                "name": item["name"].strip(),
                "symbol": item["symbol"].strip().upper(),
                "market_cap_rank": item.get("market_cap_rank"),
                "price_usd": self._number(item.get("current_price")),
                "market_cap_usd": self._number(item.get("market_cap")),
                "volume_24h_usd": self._number(item.get("total_volume")),
                "change_24h_pct": self._number(item.get("price_change_percentage_24h")),
                "source_timestamp": item.get("last_updated"),
                "received_at": received_at,
                "live_verified": False,
            }
            row["missing_fields"] = [
                field for field, value in (
                    ("market_cap_rank", row["market_cap_rank"]),
                    ("price_usd", row["price_usd"]),
                    ("market_cap_usd", row["market_cap_usd"]),
                    ("volume_24h_usd", row["volume_24h_usd"]),
                    ("change_24h_pct", row["change_24h_pct"]),
                    ("source_timestamp", row["source_timestamp"]),
                ) if value is None
            ]
            row["data_status"] = "aggregated_market_data" if not row["missing_fields"] else "partial_aggregated_market_data"
            rows.append(row)
        if len(rows) != limit:
            raise CoinGeckoDataError("CoinGecko returned an incomplete or malformed market-cap response.")
        partial_rows = [row for row in rows if row["missing_fields"]]
        result = {
            "schema_version": "1.0",
            "source": self.source,
            "attribution": "Data provided by CoinGecko",
            "attribution_url": "https://www.coingecko.com/en/api",
            "source_url": f"{self.base_url}/coins/markets",
            "sort": "market_cap_desc",
            "quote_currency": "USD",
            "limit": limit,
            "received_at": received_at,
            "cache_status": "fresh",
            "cache_age_seconds": 0,
            "data_status": "partial_aggregated_not_exchange_specific" if partial_rows else "aggregated_not_exchange_specific",
            "rows_with_missing_fields": len(partial_rows),
            "live_verified": False,
            "coins": rows,
            "limitations": [
                "Rank and market capitalization are CoinGecko aggregated market-data observations.",
                "Values are not exchange-specific prices or executable liquidity.",
                "Rows with missing fields are marked partial; null values are not inferred.",
                "Provider last_updated is distinct from service received_at.",
                "Powered by CoinGecko; prominent attribution is required.",
            ],
        }
        self._top_market_cache[limit] = (time.monotonic(), result)
        return result

    def get_coin_research(self, coin_id: str) -> dict:
        if not isinstance(coin_id, str) or not re.fullmatch(r"[a-z0-9-]{1,120}", coin_id):
            raise ValueError("CoinGecko asset ID must be a lowercase slug.")

        now = time.monotonic()
        cached = self._profile_cache.get(coin_id)
        if cached and now - cached[0] < self.profile_ttl_seconds:
            return {**cached[1], "cache_status": "cached", "cache_age_seconds": round(now - cached[0], 2)}

        detail = self._json(f"/coins/{coin_id}", {
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "false",
            "developer_data": "false",
            "sparkline": "false",
        })
        if not isinstance(detail, dict) or detail.get("id") != coin_id:
            raise CoinGeckoDataError("CoinGecko returned an invalid or mismatched asset profile.")

        received_at = self._utc_now()
        market = detail.get("market_data") if isinstance(detail.get("market_data"), dict) else {}
        links = detail.get("links") if isinstance(detail.get("links"), dict) else {}
        description = detail.get("description") if isinstance(detail.get("description"), dict) else {}
        image = detail.get("image") if isinstance(detail.get("image"), dict) else {}

        quote_data = {
            "name": detail.get("name"),
            "symbol": str(detail.get("symbol") or "").upper(),
            "price_usd": self._number((market.get("current_price") or {}).get("usd")),
            "market_cap_usd": self._number((market.get("market_cap") or {}).get("usd")),
            "volume_24h_usd": self._number((market.get("total_volume") or {}).get("usd")),
            "percent_change_24h": self._number(market.get("price_change_percentage_24h")),
            "circulating_supply": self._number(market.get("circulating_supply")),
            "total_supply": self._number(market.get("total_supply")),
            "max_supply": self._number(market.get("max_supply")),
            "market_cap_rank": detail.get("market_cap_rank"),
            "last_updated": market.get("last_updated") or detail.get("last_updated"),
        }
        quote_missing_fields = [
            field for field, value in (
                ("price_usd", quote_data["price_usd"]),
                ("market_cap_usd", quote_data["market_cap_usd"]),
                ("volume_24h_usd", quote_data["volume_24h_usd"]),
                ("percent_change_24h", quote_data["percent_change_24h"]),
            ) if value is None
        ]
        quote_status = (
            "unavailable" if len(quote_missing_fields) == 4
            else "partial" if quote_missing_fields
            else "available"
        )
        quote_data["missing_fields"] = quote_missing_fields

        profile_data = {
            "id": coin_id,
            "name": detail.get("name"),
            "symbol": str(detail.get("symbol") or "").upper(),
            "description": description.get("en"),
            "categories": detail.get("categories") or [],
            "image": image.get("large") or image.get("small"),
        }
        links_data = {
            "homepage": next((url for url in links.get("homepage", []) if isinstance(url, str) and url), None),
            "whitepaper": links.get("whitepaper"),
            "blockchain_site": [url for url in links.get("blockchain_site", []) if isinstance(url, str) and url],
            "official_forum_url": [url for url in links.get("official_forum_url", []) if isinstance(url, str) and url],
            "twitter_screen_name": links.get("twitter_screen_name"),
            "subreddit_url": links.get("subreddit_url"),
            "repos_url": links.get("repos_url"),
        }

        history_section = {
            "status": "unavailable",
            "data": [],
            "source": "CoinGecko aggregated USD OHLC",
            "source_timestamp": None,
            "received_at": received_at,
            "limitations": ["OHLC data is aggregated USD data; volume is not supplied by this endpoint."],
        }
        try:
            history_cached = self._ohlc_cache.get(coin_id)
            if history_cached and time.monotonic() - history_cached[0] < self.ohlc_ttl_seconds:
                history_section = history_cached[1]
            else:
                ohlc = self._json(f"/coins/{coin_id}/ohlc", {"vs_currency": "usd", "days": 365})
                candles = []
                if isinstance(ohlc, list):
                    for row in ohlc:
                        if not isinstance(row, list) or len(row) < 5:
                            continue
                        timestamp = self._number(row[0])
                        open_price, high, low, close = [self._number(value) for value in row[1:5]]
                        if timestamp is None or timestamp <= 0 or any(value is None or value <= 0 for value in (open_price, high, low, close)):
                            continue
                        if high < max(open_price, close, low) or low > min(open_price, close, high):
                            continue
                        candles.append({
                            "time": int(timestamp),
                            "open": open_price,
                            "high": high,
                            "low": low,
                            "close": close,
                            "volume": None,
                        })
                candles.sort(key=lambda item: item["time"])
                deduped = []
                seen_times = set()
                for candle in candles:
                    if candle["time"] in seen_times:
                        continue
                    seen_times.add(candle["time"])
                    deduped.append(candle)
                if len(deduped) >= 2:
                    history_section = {
                        "status": "available",
                        "data": deduped,
                        "source": "CoinGecko aggregated USD OHLC",
                        "source_timestamp": datetime.fromtimestamp(deduped[-1]["time"] / 1000, timezone.utc).isoformat(),
                        "received_at": self._utc_now(),
                        "limitations": ["Aggregated USD OHLC; no volume field is supplied; not an exchange-specific candle feed."],
                    }
                    self._ohlc_cache[coin_id] = (time.monotonic(), history_section)
        except CoinGeckoDataError as exc:
            history_section["error"] = str(exc)

        sections = {
            "quote": {"status": quote_status, "data": quote_data, "source_timestamp": quote_data["last_updated"], "received_at": received_at},
            "profile": {"status": "available", "data": profile_data, "source_timestamp": detail.get("last_updated"), "received_at": received_at},
            "history": history_section,
            "links": {"status": "available", "data": links_data, "source_timestamp": detail.get("last_updated"), "received_at": received_at},
        }
        unsupported_sections = ("markets", "liquidity", "social", "community", "developer", "derivatives", "on_chain", "news")
        for name in unsupported_sections:
            sections[name] = {
                "status": "unavailable",
                "data": None,
                "source": "not supplied by current CoinGecko adapter",
                "source_timestamp": None,
                "received_at": received_at,
                "reason": "This section is not provided by the current free aggregated-data adapter; no substitute values are inferred.",
            }
        available = [name for name, section in sections.items() if section.get("status") in {"available", "partial"}]
        partial_sections = [name for name, section in sections.items() if section.get("status") == "partial"]
        unavailable = [name for name, section in sections.items() if section.get("status") == "unavailable"]
        result = {
            "schema_version": "1.0",
            "asset_id": coin_id,
            "source": self.source,
            "source_url": f"https://www.coingecko.com/en/coins/{coin_id}",
            "attribution": "Data provided by CoinGecko",
            "attribution_url": "https://www.coingecko.com/en/api",
            "data_status": "partial_aggregated_not_exchange_specific" if partial_sections or unavailable else "aggregated_not_exchange_specific",
            "live_verified": False,
            "received_at": received_at,
            "available_sections": available,
            "partial_sections": partial_sections,
            "unavailable": unavailable,
            "sections": sections,
            "limitations": [
                "Powered by CoinGecko; public display must retain prominent attribution.",
                "USD prices and OHLC are aggregated provider observations, not exchange-specific trades or executable liquidity.",
                "Daily OHLC history is limited to the public endpoint's available window and may be revised by the provider.",
                "The OHLC endpoint does not provide volume; volume is not invented or substituted.",
                "Community, developer, social, exchange-market and liquidity sections are not requested by this free public-data adapter.",
            ],
        }
        self._profile_cache[coin_id] = (time.monotonic(), result)
        return {**result, "cache_status": "fresh", "cache_age_seconds": 0}
