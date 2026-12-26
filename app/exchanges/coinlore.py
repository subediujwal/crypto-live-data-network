"""Keyless CoinLore adapter for the Top-10,000 aggregated market directory.

CoinLore documents commercial and personal use with visible attribution, no
API key, no monthly quota, 100 records per page, and market snapshots refreshed
every few minutes. Requests are deliberately sequential and cached locally.
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
import json
import math
import threading
import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.exchanges.coinlore_mcp import CoinLoreMCPAdapter


from app.provider_data_use import guarded_transport

from app.provider_data_use import ProviderDataUseError, require_provider_clearance


class CoinLoreDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, retry_after: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class CoinLoreAdapter:
    base_url = "https://api.coinlore.net/api/v2"
    endpoint = "/tickers/"
    source = "CoinLore API (aggregated market data)"
    limit = 10000
    page_size = 100
    cache_ttl_seconds = 300
    refresh_retry_cooldown_seconds = 300
    max_cached_research_assets = 200

    def __init__(self, http_get=None, timeout_seconds: float = 15.0, sleeper=None, mcp_adapter=None):
        self._http_get = guarded_transport("coinlore", http_get or self._default_http_get, CoinLoreDataError)
        self._mcp_research = mcp_adapter or CoinLoreMCPAdapter(sleeper=sleeper)
        self._sleep = sleeper or time.sleep
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._request_lock = threading.Lock()
        self._last_request_started = 0.0
        self._cooldown_until = 0.0
        self._cache: tuple[float, dict] | None = None
        self._directory_lock = threading.Lock()
        self._directory_assets_cache: tuple[float, list[dict], str] | None = None
        self._directory_catalogue_stats: dict | None = None
        self._directory_price_cache: dict[str, tuple[float, dict]] = {}
        self._directory_search_cache: dict[str, tuple[float, dict]] = {}
        self._research_lock = threading.Lock()
        self._research_cache: OrderedDict[str, dict[str, tuple[float, dict]]] = OrderedDict()
        self._refresh_state_lock = threading.Lock()
        self._refresh_thread: threading.Thread | None = None
        self._refresh_status = "idle"
        self._refresh_pages_completed = 0
        self._refresh_partial_coins: list[dict] = []
        self._refresh_partial_received_at: str | None = None
        self._refresh_error: str | None = None
        self._last_refresh_failure_monotonic = 0.0
        self._refresh_started_at: str | None = None
        self._refresh_finished_at: str | None = None

    def _partial_snapshot_unlocked(self) -> dict | None:
        if not self._refresh_partial_coins:
            return None
        return {
            "schema_version": "1.0",
            "source": self.source,
            "source_url": f"{self.base_url}{self.endpoint}",
            "sort": "market_cap_desc",
            "quote_currency": "USD",
            "limit": self.limit,
            "partial": True,
            "pages_completed": self._refresh_pages_completed,
            "pages_total": 100,
            "partial_count": len(self._refresh_partial_coins),
            "received_at": self._refresh_partial_received_at,
            "data_status": "partial_rankings",
            "live_verified": False,
            "coins": [dict(row) for row in self._refresh_partial_coins[:1000]],
        }

    def refresh_status(self) -> dict:
        """Return process-local refresh state without waiting for the 100-page fetch lock."""
        now = time.monotonic()
        cached = self._cache
        if cached is not None and now - cached[0] < self.cache_ttl_seconds:
            return {
                "status": "ready", "pages_completed": 100, "pages_total": 100,
                "progress_pct": 100, "cache_age_seconds": round(now - cached[0], 2),
                "received_at": cached[1].get("received_at"), "error": None,
                "partial_snapshot": None,
            }
        with self._refresh_state_lock:
            status = "idle" if self._refresh_status == "ready" else self._refresh_status
            return {
                "status": status,
                "pages_completed": self._refresh_pages_completed,
                "pages_total": 100,
                "progress_pct": self._refresh_pages_completed,
                "started_at": self._refresh_started_at,
                "finished_at": self._refresh_finished_at,
                "error": self._refresh_error,
                "partial_snapshot": self._partial_snapshot_unlocked(),
            }

    def start_background_refresh(self, *, force: bool = False) -> dict:
        """Start one daemon refresh without holding the HTTP request open for ~100 seconds."""
        current = self.refresh_status()
        if current["status"] == "ready":
            return current
        with self._refresh_state_lock:
            if self._refresh_thread is not None and self._refresh_thread.is_alive():
                return {
                    "status": self._refresh_status,
                    "pages_completed": self._refresh_pages_completed,
                    "pages_total": 100,
                    "progress_pct": self._refresh_pages_completed,
                    "started_at": self._refresh_started_at,
                    "finished_at": self._refresh_finished_at,
                    "error": self._refresh_error,
                    "partial_snapshot": self._partial_snapshot_unlocked(),
                }
            if self._refresh_status == "failed" and not force:
                return {
                    "status": self._refresh_status,
                    "pages_completed": self._refresh_pages_completed,
                    "pages_total": 100,
                    "progress_pct": self._refresh_pages_completed,
                    "started_at": self._refresh_started_at,
                    "finished_at": self._refresh_finished_at,
                    "error": self._refresh_error,
                    "partial_snapshot": self._partial_snapshot_unlocked(),
                }
            if self._refresh_status == "failed" and force:
                now = time.monotonic()
                elapsed = now - self._last_refresh_failure_monotonic
                local_remaining = self.refresh_retry_cooldown_seconds - elapsed
                provider_remaining = self._cooldown_until - now
                remaining = max(local_remaining, provider_remaining)
                if remaining > 0:
                    return {
                        "status": "cooldown",
                        "pages_completed": self._refresh_pages_completed,
                        "pages_total": 100,
                        "progress_pct": self._refresh_pages_completed,
                        "started_at": self._refresh_started_at,
                        "finished_at": self._refresh_finished_at,
                        "error": self._refresh_error,
                        "retry_after_seconds": max(1, int(remaining + 0.999)),
                        "partial_snapshot": self._partial_snapshot_unlocked(),
                    }
            self._last_refresh_failure_monotonic = 0.0
            self._refresh_status = "refreshing"
            self._refresh_pages_completed = 0
            self._refresh_partial_coins = []
            self._refresh_partial_received_at = None
            self._refresh_error = None
            self._refresh_started_at = datetime.now(timezone.utc).isoformat()
            self._refresh_finished_at = None
            self._refresh_thread = threading.Thread(
                target=self._run_background_refresh,
                name="coinlore-top-10000-refresh",
                daemon=True,
            )
            self._refresh_thread.start()
        return self.refresh_status()

    def _run_background_refresh(self) -> None:
        try:
            self.get_top_market_cap()
        except Exception as exc:
            with self._refresh_state_lock:
                self._refresh_status = "failed"
                self._refresh_error = str(exc)
                self._last_refresh_failure_monotonic = time.monotonic()
                self._refresh_finished_at = datetime.now(timezone.utc).isoformat()
        else:
            with self._refresh_state_lock:
                self._refresh_status = "ready"
                self._refresh_pages_completed = 100
                self._refresh_error = None
                self._last_refresh_failure_monotonic = 0.0
                self._refresh_finished_at = datetime.now(timezone.utc).isoformat()

    def _default_http_get(self, url: str, timeout: float) -> bytes:
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "CryptoLiveDataNetwork/1.0",
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise CoinLoreDataError(
                f"CoinLore returned HTTP {exc.code}.",
                status_code=exc.code,
                retry_after=exc.headers.get("Retry-After"),
            ) from exc
        except (URLError, OSError) as exc:
            raise CoinLoreDataError("Unable to reach the CoinLore API.") from exc

    def _request_json(self, url: str):
        """Serialize all CoinLore calls and observe its approximately 1 req/sec fair-use guidance."""
        with self._request_lock:
            now = time.monotonic()
            elapsed = now - self._last_request_started
            pacing_wait = max(0.0, 1.0 - elapsed) if self._last_request_started else 0.0
            cooldown_wait = max(0.0, self._cooldown_until - now)
            wait = max(pacing_wait, cooldown_wait)
            if wait:
                self._sleep(wait)
            self._last_request_started = time.monotonic()
            try:
                raw = self._http_get(url, self.timeout_seconds)
            except CoinLoreDataError as exc:
                if exc.status_code in (429, 503):
                    try:
                        cooldown = max(1.0, float(exc.retry_after or 1.0))
                    except (TypeError, ValueError):
                        try:
                            retry_at = parsedate_to_datetime(exc.retry_after)
                            if retry_at.tzinfo is None:
                                retry_at = retry_at.replace(tzinfo=timezone.utc)
                            cooldown = max(1.0, retry_at.timestamp() - time.time())
                        except (TypeError, ValueError, OverflowError):
                            cooldown = 1.0
                    self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)
                raise
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CoinLoreDataError("CoinLore returned malformed JSON.") from exc
        if not isinstance(payload, (dict, list)):
            raise CoinLoreDataError("CoinLore returned an unexpected response shape.")
        return payload

    def get_asset_catalogue(self) -> dict:
        """Return the complete lightweight asset identity catalogue without fetching quotes."""
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreDataError(str(exc), status_code=451) from exc
        with self._directory_lock:
            now = time.monotonic()
            cached = self._directory_assets_cache
            if cached and now - cached[0] < 86400:
                age = now - cached[0]
                stats = self._directory_catalogue_stats or {}
                return {
                    "source": "CoinLore global asset catalogue",
                    "source_url": f"{self.base_url}/assets/",
                    "received_at": cached[2],
                    "catalogue_raw_count": stats.get("raw_count"),
                    "catalogue_count": len(cached[1]),
                    "invalid_rows": stats.get("invalid_rows"),
                    "duplicate_ids": stats.get("duplicate_ids"),
                    "assets": [dict(item) for item in cached[1]],
                    "cache_status": "cached",
                    "cache_age_seconds": round(age, 2),
                    "data_status": "asset_identity_catalogue",
                    "live_verified": False,
                }

            url = f"{self.base_url}/assets/"
            payload = self._request_json(url)
            rows = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                raise CoinLoreDataError("CoinLore asset catalogue returned an invalid result list.")

            assets = []
            seen_ids = set()
            invalid_rows = 0
            duplicate_ids = 0
            for item in rows:
                if not isinstance(item, dict):
                    invalid_rows += 1
                    continue
                asset_id = item.get("id")
                name = item.get("name")
                symbol = item.get("symbol")
                if isinstance(asset_id, int) and not isinstance(asset_id, bool):
                    asset_id = str(asset_id)
                if not all(isinstance(value, str) and value.strip()
                           for value in (asset_id, name, symbol)):
                    invalid_rows += 1
                    continue
                if asset_id in seen_ids:
                    duplicate_ids += 1
                    continue
                seen_ids.add(asset_id)
                provider_rank = item.get("rank")
                if not isinstance(provider_rank, int) or isinstance(provider_rank, bool) or provider_rank < 1:
                    provider_rank = None
                assets.append({
                    "id": asset_id,
                    "name": name,
                    "symbol": symbol.strip().upper(),
                    "slug": item.get("nameid"),
                    "market_cap_rank": provider_rank,
                    "provider_rank": provider_rank,
                })

            if not assets:
                raise CoinLoreDataError("CoinLore asset catalogue contained no valid asset identities.")
            received_at = datetime.now(timezone.utc).isoformat()
            self._directory_assets_cache = (time.monotonic(), assets, received_at)
            self._directory_catalogue_stats = {
                "raw_count": len(rows),
                "invalid_rows": invalid_rows,
                "duplicate_ids": duplicate_ids,
            }
            return {
                "source": "CoinLore global asset catalogue",
                "source_url": url,
                "received_at": received_at,
                "catalogue_raw_count": len(rows),
                "catalogue_count": len(assets),
                "invalid_rows": invalid_rows,
                "duplicate_ids": duplicate_ids,
                "assets": [dict(item) for item in assets],
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "data_status": "asset_identity_catalogue",
                "live_verified": False,
                "limitations": [
                    "This endpoint supplies asset identity metadata, not proof of a tradable market.",
                    "Symbols are not globally unique; ambiguous symbols are excluded during venue matching.",
                    "Asset metadata receipt time is not a market-price event timestamp.",
                ],
            }

    def get_directory(self, *, search: str = "", page: int = 1, limit: int = 50) -> dict:
        """Return a keyless global asset directory, using CoinLore search or its lightweight asset list."""
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreDataError(str(exc), status_code=451) from exc
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            raise ValueError("page must be at least 1")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if not isinstance(search, str) or len(search) > 100:
            raise ValueError("search must be 100 characters or fewer")

        term = search.strip()
        received_at = datetime.now(timezone.utc).isoformat()
        source = "CoinLore API v2 (keyless global catalogue)"
        if term:
            if page != 1:
                raise ValueError("CoinLore search returns one page of up to 20 matches")
            cache_key = term.casefold()
            with self._directory_lock:
                now = time.monotonic()
                for expired_key, (cached_at, _value) in list(self._directory_search_cache.items()):
                    if now - cached_at >= 60:
                        self._directory_search_cache.pop(expired_key, None)
                cached = self._directory_search_cache.get(cache_key)
                if cached and now - cached[0] < 60:
                    return {**cached[1], "cache_status": "cached",
                            "cache_age_seconds": round(now - cached[0], 2)}
                id_search = term.isdigit()
                if id_search:
                    query = urlencode({
                        "ids": term,
                        "include": "market_cap,volume_24h,change_24h",
                    })
                    url = f"{self.base_url}/price/?{query}"
                    payload = self._request_json(url)
                    data = payload.get("data") if isinstance(payload, dict) else None
                    if not isinstance(data, dict):
                        raise CoinLoreDataError("CoinLore ID lookup returned an invalid result object.")
                    matched = data.get(term)
                    rows = [matched] if isinstance(matched, dict) and str(matched.get("id", "")) == term else []
                else:
                    query = urlencode({"q": term, "include": "market"})
                    url = f"{self.base_url}/search/?{query}"
                    payload = self._request_json(url)
                    rows = payload.get("data") if isinstance(payload, dict) else None
                    if not isinstance(rows, list):
                        raise CoinLoreDataError("CoinLore search returned an invalid result list.")
                meta = payload.get("meta", {}) if isinstance(payload, dict) else {}
                source_timestamp = meta.get("synced_at") if isinstance(meta, dict) else None
                response_received_at = datetime.now(timezone.utc).isoformat()
                coins = []
                for item in rows[:min(limit, 20)]:
                    if not isinstance(item, dict):
                        continue
                    coin_id = item.get("id")
                    if isinstance(coin_id, int) and not isinstance(coin_id, bool):
                        coin_id = str(coin_id)
                    name = item.get("name")
                    symbol = item.get("symbol")
                    if not all(isinstance(value, str) and value.strip()
                               for value in (coin_id, name, symbol)):
                        continue
                    provider_rank = item.get("rank", item.get("market_cap_rank"))
                    if not isinstance(provider_rank, int) or isinstance(provider_rank, bool) or provider_rank < 1:
                        provider_rank = None
                    prices = item.get("prices")
                    price_value = (
                        prices.get("USD") if isinstance(prices, dict)
                        else item.get("price_usd", item.get("price"))
                    )
                    price = self._optional_number(price_value, "USD price")
                    market_cap = self._optional_number(item.get("market_cap_usd", item.get("market_cap")), "USD market cap")
                    volume = self._optional_number(item.get("volume_24h_usd", item.get("volume_24h")), "24-hour volume")
                    change = self._optional_number(item.get("percent_change_24h", item.get("change_24h_pct")), "24-hour change")
                    missing_fields = [
                        field for field, value in (
                            ("price", price), ("market_cap", market_cap),
                            ("volume_24h", volume), ("change_24h", change),
                        ) if value is None
                    ]
                    coins.append({
                        "id": coin_id, "name": name, "symbol": symbol.upper(),
                        "slug": item.get("nameid"),
                        "market_cap_rank": provider_rank,
                        "provider_rank": provider_rank,
                        "price_usd": price,
                        "market_cap_usd": market_cap,
                        "volume_24h_usd": volume,
                        "change_24h_pct": change,
                        "source_timestamp": self._optional_source_timestamp(source_timestamp),
                        "received_at": response_received_at,
                        "data_status": ("price_unavailable" if all(value is None for value in (price, market_cap, volume, change)) else ("aggregated_market_data" if not missing_fields else "partial_market_data")),
                        "missing_fields": missing_fields,
                        "live_verified": False,
                    })
                result = {
                    "schema_version": "1.0", "source": source,
                    "source_url": url, "catalogue_received_at": response_received_at,
                    "catalogue_count": None, "search": term, "page": 1,
                    "limit": min(limit, 20), "total": len(coins), "pages": 1,
                    "search_limited": True, "search_result_limit": 20,
                    "price_data_status": "aggregated_not_exchange_specific" if any(item.get("price_usd") is not None for item in coins) else "price_unavailable",
                    "live_verified": False, "coins": coins,
                    "cache_status": "fresh", "cache_age_seconds": 0,
                    "limitations": [
                        (
                            "Numeric queries resolve as exact CoinLore provider IDs via /price/."
                            if id_search else
                            "Text search supports names, symbols, slugs and token contract addresses; up to 20 matches are returned."
                        ),
                        "USD prices are aggregated provider observations, not exchange-specific latest trades.",
                        "A missing price or timestamp remains unavailable; it is never filled with zero or the current time.",
                    ],
                }
                self._directory_search_cache[cache_key] = (time.monotonic(), result)
                return result

        with self._directory_lock:
            now = time.monotonic()
            assets_cache = self._directory_assets_cache
            if assets_cache and now - assets_cache[0] < 86400:
                assets = assets_cache[1]
                catalogue_received_at = assets_cache[2]
                catalogue_cache_status = "cached"
                catalogue_cache_age = round(now - assets_cache[0], 2)
            else:
                payload = self._request_json(f"{self.base_url}/assets/")
                rows = payload.get("data") if isinstance(payload, dict) else None
                if not isinstance(rows, list):
                    raise CoinLoreDataError("CoinLore asset directory returned an invalid result list.")
                assets = []
                seen = set()
                invalid_rows = 0
                duplicate_ids = 0
                for item in rows:
                    if not isinstance(item, dict):
                        invalid_rows += 1
                        continue
                    coin_id, name, symbol = item.get("id"), item.get("name"), item.get("symbol")
                    if isinstance(coin_id, int) and not isinstance(coin_id, bool):
                        coin_id = str(coin_id)
                    if not all(isinstance(value, str) and value.strip()
                               for value in (coin_id, name, symbol)):
                        invalid_rows += 1
                        continue
                    if coin_id in seen:
                        duplicate_ids += 1
                        continue
                    seen.add(coin_id)
                    provider_rank = item.get("rank")
                    if not isinstance(provider_rank, int) or isinstance(provider_rank, bool) or provider_rank < 1:
                        provider_rank = None
                    assets.append({
                        "id": coin_id, "name": name, "symbol": symbol.upper(),
                        "slug": item.get("nameid"), "market_cap_rank": provider_rank,
                        "provider_rank": provider_rank,
                    })
                if not assets:
                    raise CoinLoreDataError("CoinLore asset directory contained no valid assets.")
                catalogue_received_at = datetime.now(timezone.utc).isoformat()
                self._directory_assets_cache = (time.monotonic(), assets, catalogue_received_at)
                self._directory_catalogue_stats = {
                    "raw_count": len(rows),
                    "invalid_rows": invalid_rows,
                    "duplicate_ids": duplicate_ids,
                }
                catalogue_cache_status = "fresh"
                catalogue_cache_age = 0

            term_key = term.casefold()
            matches = assets if not term_key else [
                item for item in assets
                if term_key in item["name"].casefold()
                or term_key in item["symbol"].casefold()
                or term_key in str(item.get("slug") or "").casefold()
                or term_key in item["id"].casefold()
            ]
            total = len(matches)
            start = (page - 1) * limit
            selected = matches[start:start + limit]
            prices = {}
            missing_ids = []
            now = time.monotonic()
            for item in selected:
                coin_id = item["id"]
                cached = self._directory_price_cache.get(coin_id)
                if cached and now - cached[0] < 60:
                    prices[coin_id] = cached[1]
                else:
                    missing_ids.append(coin_id)

            price_error = None
            if missing_ids:
                query = urlencode({"id": ",".join(missing_ids), "currency": "USD"})
                price_url = f"{self.base_url}/ticker/?{query}"
                try:
                    price_payload = self._request_json(price_url)
                    quote_rows = price_payload.get("data") if isinstance(price_payload, dict) else None
                    if not isinstance(quote_rows, list):
                        raise CoinLoreDataError("CoinLore ticker returned an invalid quote list.")
                    meta = price_payload.get("meta", {}) if isinstance(price_payload, dict) else {}
                    source_timestamp = meta.get("synced_at") if isinstance(meta, dict) else None
                    quote_received_at = datetime.now(timezone.utc).isoformat()
                    for quote in quote_rows:
                        if not isinstance(quote, dict):
                            continue
                        quote_id = quote.get("id")
                        if isinstance(quote_id, int) and not isinstance(quote_id, bool):
                            quote_id = str(quote_id)
                        if not isinstance(quote_id, str):
                            continue
                        normalized = {
                            "price_usd": self._optional_number(quote.get("price_usd", quote.get("price")), "USD price"),
                            "market_cap_usd": self._optional_number(quote.get("market_cap_usd", quote.get("market_cap")), "USD market cap"),
                            "volume_24h_usd": self._optional_number(quote.get("volume_24h_usd", quote.get("volume_24h")), "24-hour volume"),
                            "change_24h_pct": self._optional_number(quote.get("percent_change_24h", quote.get("change_24h_pct")), "24-hour change"),
                            "source_timestamp": self._optional_source_timestamp(source_timestamp),
                            "received_at": quote_received_at,
                        }
                        prices[quote_id] = normalized
                        self._directory_price_cache[quote_id] = (time.monotonic(), normalized)
                    for coin_id in missing_ids:
                        if coin_id not in prices:
                            normalized = {
                                "price_usd": None, "market_cap_usd": None,
                                "volume_24h_usd": None, "change_24h_pct": None,
                                "source_timestamp": self._optional_source_timestamp(source_timestamp), "received_at": quote_received_at,
                            }
                            prices[coin_id] = normalized
                            self._directory_price_cache[coin_id] = (time.monotonic(), normalized)
                except CoinLoreDataError as exc:
                    price_error = {
                        "error": str(exc), "upstream_status": exc.status_code,
                        "retry_after": exc.retry_after,
                    }

            coins = []
            for item in selected:
                quote = prices.get(item["id"], {})
                price = quote.get("price_usd")
                metrics = {
                    "price": price,
                    "market_cap": quote.get("market_cap_usd"),
                    "volume_24h": quote.get("volume_24h_usd"),
                    "change_24h": quote.get("change_24h_pct"),
                }
                missing_fields = [field for field, value in metrics.items() if value is None]
                coins.append({
                    **item,
                    "price_usd": metrics["price"],
                    "market_cap_usd": metrics["market_cap"],
                    "volume_24h_usd": metrics["volume_24h"],
                    "change_24h_pct": metrics["change_24h"],
                    "source_timestamp": quote.get("source_timestamp"),
                    "received_at": quote.get("received_at"),
                    "data_status": ("price_unavailable" if all(value is None for value in metrics.values()) else ("aggregated_market_data" if not missing_fields else "partial_market_data")),
                    "missing_fields": missing_fields,
                    "live_verified": False,
                })

            return {
                "schema_version": "1.0", "source": source,
                "source_url": f"{self.base_url}/assets/",
                "catalogue_received_at": catalogue_received_at,
                "catalogue_cache_status": catalogue_cache_status,
                "catalogue_cache_age_seconds": catalogue_cache_age,
                "catalogue_count": len(assets), "search": term,
                "page": page, "limit": limit, "total": total,
                "pages": (total + limit - 1) // limit,
                "search_limited": False,
                "price_data_status": "aggregated_not_exchange_specific" if not price_error and any(item.get("price_usd") is not None for item in coins) else "price_unavailable",
                "price_error": price_error,
                "live_verified": False, "coins": coins,
                "cache_status": "fresh" if missing_ids else ("cached" if selected else "not_needed"),
                "cache_age_seconds": (
                    0 if missing_ids else
                    round(max((time.monotonic() - self._directory_price_cache[item["id"]][0]
                               for item in selected if item["id"] in self._directory_price_cache), default=0), 2)
                ),
                "limitations": [
                    "The asset directory lists provider assets; listing does not prove an active tradable market.",
                    "USD quotes are aggregated provider observations, not exchange-specific latest trades.",
                    "CoinLore's source timestamps are preserved when supplied; missing timestamps remain unavailable.",
                ],
            }

    def resolve_directory_identity(self, *, symbol: str, name: str) -> dict:
        """Resolve a provider row against the complete cached CoinLore ID/name/symbol catalogue.

        This intentionally avoids the 20-result text-search endpoint. The full
        asset list is cached for 24 hours by get_directory(); quote enrichment
        for one row is sufficient to initialize that identity snapshot.
        """
        if not isinstance(symbol, str) or not symbol.strip() or len(symbol) > 32:
            raise ValueError("symbol must be a non-empty string of at most 32 characters")
        if not isinstance(name, str) or not name.strip() or len(name) > 160:
            raise ValueError("name must be a non-empty string of at most 160 characters")
        expected_symbol = symbol.strip().upper()
        expected_name = name.strip().casefold()

        # Prime or refresh the complete provider identity snapshot. A single
        # row is enough; identity matching below uses the full cached assets.
        first = self.get_directory(search="", page=1, limit=1)
        if first.get("search_limited") is not False or not first.get("catalogue_received_at"):
            raise CoinLoreDataError("CoinLore full identity catalogue is unavailable or incomplete.")

        with self._directory_lock:
            cached = self._directory_assets_cache
            if not cached or cached[2] != first.get("catalogue_received_at"):
                raise CoinLoreDataError("CoinLore identity catalogue changed during resolution.")
            assets = [dict(item) for item in cached[1]]
            catalogue_received_at = cached[2]

        matches = [
            item for item in assets
            if str(item.get("symbol") or "").strip().upper() == expected_symbol
            and str(item.get("name") or "").strip().casefold() == expected_name
            and str(item.get("id") or "").isdigit()
        ]
        if len(matches) != 1:
            reason = (
                "Multiple CoinLore assets match the exact name and symbol."
                if len(matches) > 1
                else "No CoinLore asset matches the exact name and symbol."
            )
            raise ValueError(reason)

        item = matches[0]
        return {
            "id": str(item["id"]),
            "name": str(item["name"]),
            "symbol": str(item["symbol"]).upper(),
            "match_count": 1,
            "catalogue_count": len(assets),
            "catalogue_received_at": catalogue_received_at,
            "identity_match": "exact_name_symbol_in_complete_catalogue",
        }

    def get_coin_research(self, coin_id: str) -> dict:
        """Return available profile, market, social, historical and analysis fields for one CoinLore asset."""
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreDataError(str(exc), status_code=451) from exc
        if not isinstance(coin_id, str) or not coin_id.isdigit() or len(coin_id) > 20:
            raise CoinLoreDataError("CoinLore asset ID must be a numeric provider ID.")

        specs = {
            "quote": ("/ticker/", "id", 60),
            "profile": ("/coin/info/", "id", 86400),
            "markets": ("/coin/markets/", "id", 300),
            "liquidity": ("/coin/liquidity/", "id", 300),
            "social": ("/coin/social_stats/", "id", 3600),
            "history": ("/coin/ohlcv/", "coin", 900),
            "intraday": ("/coin/history/", "id", 300),
            "sparklines": ("/sparklines/", "ids", 900),
            "technicals": ("/coin/technicals/", "id", 3600),
            "performance": ("/performance/", "id", 3600),
            "forecast": ("/coin/forecast/", "id", 3600),
        }
        requested_at = datetime.now(timezone.utc).isoformat()
        sections = {}
        stop_remaining = False
        stop_reason = None
        with self._research_lock:
            cache = self._research_cache.get(coin_id)
            if cache is None:
                if len(self._research_cache) >= self.max_cached_research_assets:
                    self._research_cache.popitem(last=False)
                cache = {}
                self._research_cache[coin_id] = cache
            else:
                self._research_cache.move_to_end(coin_id)
            for name, (path, parameter, ttl) in specs.items():
                now = time.monotonic()
                cached = cache.get(name)
                if cached and now - cached[0] < ttl:
                    sections[name] = {
                        **cached[1], "cache_status": "cached",
                        "cache_age_seconds": round(now - cached[0], 2),
                    }
                    continue
                if stop_remaining:
                    sections[name] = {
                        "status": "not_requested",
                        "reason": stop_reason or "Remaining requests were stopped because the provider was unavailable.",
                        "source_timestamp": None, "received_at": None,
                    }
                    continue
                extras = {"limit": 365} if name == "history" else (
                    {"interval": "1h", "limit": 24} if name == "intraday" else (
                        {"period": "1y"} if name == "sparklines" else {}
                    )
                )
                query = urlencode({parameter: coin_id, **extras})
                url = f"{self.base_url}{path}?{query}"
                try:
                    payload = self._request_json(url)
                except CoinLoreDataError as exc:
                    sections[name] = {
                        "status": "unavailable", "error": str(exc),
                        "upstream_status": exc.status_code, "retry_after": exc.retry_after,
                        "source_timestamp": None,
                        "received_at": datetime.now(timezone.utc).isoformat(),
                    }
                    if exc.status_code in (429, 503) or exc.status_code is None or exc.status_code >= 500:
                        stop_remaining = True
                        failure = f"HTTP {exc.status_code}" if exc.status_code is not None else "a transport or response error"
                        stop_reason = f"A previous CoinLore endpoint returned {failure}; remaining calls were stopped to respect provider limits and availability."
                    continue
                meta = payload.get("meta", {}) if isinstance(payload, dict) else {}
                source_timestamp = None
                if isinstance(meta, dict):
                    source_timestamp = meta.get("synced_at")
                if not source_timestamp and isinstance(payload, dict):
                    source_timestamp = payload.get("updated_at") or payload.get("generated_at")
                section = {
                    "status": "available",
                    "data": payload.get("data", payload) if isinstance(payload, dict) else payload,
                    "raw": payload,
                    "source_timestamp": source_timestamp,
                    "received_at": datetime.now(timezone.utc).isoformat(),
                    "cache_status": "fresh",
                    "cache_age_seconds": 0,
                }
                cache[name] = (time.monotonic(), section)
                sections[name] = section

        sections["mcp_research"] = self._mcp_research.get_research(coin_id)
        available = [name for name, value in sections.items() if value.get("status") == "available"]
        unavailable = [name for name, value in sections.items() if value.get("status") != "available"]
        received_at = datetime.now(timezone.utc).isoformat()
        return {
            "schema_version": "1.0",
            "asset_id": coin_id,
            "source": self.source,
            "source_url": f"{self.base_url}/coin/info/?id={coin_id}",
            "requested_at": requested_at,
            "received_at": received_at,
            "data_status": "complete" if not unavailable else ("partial" if available else "unavailable"),
            "live_verified": False,
            "available_sections": available,
            "unavailable_sections": unavailable,
            "sections": sections,
            "limitations": [
                "CoinLore fields are aggregated provider observations, not exchange-specific trade data.",
                "Fields absent from a provider response are not inferred or fabricated.",
                "Technical indicators are provider daily snapshots; forecasts are model outputs, not guaranteed future prices.",
                "Historical OHLCV coverage is limited to the provider endpoint's available window.",
                "Each provider section retains its own source timestamp when supplied and its service receipt timestamp.",
                "MCP research adds support/resistance, historical benchmark correlations, model backtest accuracy and recent external headlines when available; external headlines are not verified by CoinLore and technical levels are not guaranteed to hold.",
            ],
        }

    @staticmethod
    def _number(value, field: str, *, required: bool = True):
        if not required and (value is None or value == ""):
            return None
        if isinstance(value, bool):
            raise CoinLoreDataError(f"CoinLore returned invalid {field}.")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise CoinLoreDataError(f"CoinLore returned invalid {field}.") from exc
        if not math.isfinite(number):
            raise CoinLoreDataError(f"CoinLore returned non-finite {field}.")
        return number

    @classmethod
    def _optional_number(cls, value, field: str):
        """Return a finite optional quote value; malformed optional fields stay unknown."""
        try:
            return cls._number(value, field, required=False)
        except CoinLoreDataError:
            return None

    @staticmethod
    def _optional_source_timestamp(value) -> str | None:
        """Accept only timezone-aware ISO provider timestamps; never invent receipt time."""
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                return None
        except ValueError:
            return None
        return value

    def get_cached_top_market_cap(self) -> dict | None:
        """Return a complete, unexpired snapshot without waiting for or starting provider work."""
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreDataError(str(exc), status_code=451) from exc
        cached = self._cache
        if cached is None:
            return None
        now = time.monotonic()
        age = now - cached[0]
        if age >= self.cache_ttl_seconds:
            return None
        return {
            **cached[1],
            "cache_status": "cached",
            "cache_age_seconds": round(age, 2),
        }

    def get_top_market_cap(self) -> dict:
        try:
            require_provider_clearance("coinlore")
        except ProviderDataUseError as exc:
            raise CoinLoreDataError(str(exc), status_code=451) from exc
        with self._lock:
            now = time.monotonic()
            if self._cache is not None and now - self._cache[0] < self.cache_ttl_seconds:
                cached = self._cache[1]
                return {**cached, "cache_status": "cached",
                        "cache_age_seconds": round(now - self._cache[0], 2)}

            normalized = []
            provider_timestamps = []
            provider_page_timestamps = []
            collection_started_at = datetime.now(timezone.utc).isoformat()
            for start in range(0, self.limit, self.page_size):
                query = urlencode({"start": start, "limit": self.page_size, "currency": "USD"})
                url = f"{self.base_url}{self.endpoint}?{query}"
                payload = self._request_json(url)
                rows = payload.get("data") if isinstance(payload, dict) else None
                meta = payload.get("meta") if isinstance(payload, dict) else None
                if not isinstance(rows, list) or len(rows) != self.page_size:
                    raise CoinLoreDataError(f"CoinLore page at offset {start} did not return exactly 100 assets.")
                if not isinstance(meta, dict):
                    raise CoinLoreDataError("CoinLore response omitted pagination and timestamp metadata.")
                page_source_timestamp = meta.get("synced_at")
                if page_source_timestamp:
                    if not isinstance(page_source_timestamp, str):
                        raise CoinLoreDataError("CoinLore page returned an invalid synced_at timestamp.")
                    try:
                        parsed_timestamp = datetime.fromisoformat(
                            page_source_timestamp.replace("Z", "+00:00")
                        )
                        if parsed_timestamp.tzinfo is None:
                            raise ValueError("timestamp must include a timezone")
                    except ValueError as exc:
                        raise CoinLoreDataError(
                            "CoinLore page returned an invalid synced_at timestamp."
                        ) from exc
                    provider_timestamps.append(page_source_timestamp)
                if start < self.limit - self.page_size and meta.get("next_start") != start + self.page_size:
                    raise CoinLoreDataError("CoinLore pagination sequence was incomplete.")
                if start == self.limit - self.page_size and meta.get("next_start") not in (None, self.limit):
                    raise CoinLoreDataError("CoinLore final page returned an unexpected next offset.")

                page_coins = []
                for row_index, item in enumerate(rows):
                    if not isinstance(item, dict):
                        raise CoinLoreDataError("CoinLore returned an invalid asset row.")
                    provider_rank = item.get("rank")
                    if provider_rank is not None and (
                            not isinstance(provider_rank, int) or isinstance(provider_rank, bool)
                            or provider_rank < 1):
                        raise CoinLoreDataError("CoinLore returned an invalid provider market-cap rank.")
                    # CoinLore documents /tickers/ as market-cap ordered. Use the
                    # verified page position as our directory rank when provider
                    # rank is null; retain the provider value separately.
                    directory_rank = start + row_index + 1
                    asset_id = item.get("id")
                    name, symbol = item.get("name"), item.get("symbol")
                    if (asset_id is None or not str(asset_id).isdigit() or len(str(asset_id)) > 20
                            or not isinstance(name, str) or not name.strip()
                            or not isinstance(symbol, str) or not symbol.strip()):
                        raise CoinLoreDataError("CoinLore returned incomplete asset identity.")
                    # Identity and provider ordering are sufficient to keep an asset
                    # visible. Missing quote fields must not blank the entire directory.
                    price = self._number(item.get("price_usd"), "USD price", required=False)
                    market_cap = self._number(item.get("market_cap_usd"), "USD market cap", required=False)
                    change = self._number(item.get("percent_change_24h"), "24-hour change", required=False)
                    volume = self._number(item.get("volume_24h_usd"), "24-hour volume", required=False)
                    missing_fields = [
                        field for field, value in (
                            ("price", price), ("market_cap", market_cap),
                            ("volume_24h", volume), ("change_24h", change),
                        ) if value is None
                    ]
                    coin_row = {
                        "id": str(asset_id),
                        "name": name,
                        "symbol": symbol,
                        "market_cap_rank": directory_rank,
                        "provider_rank": provider_rank,
                        "price_usd": price,
                        "market_cap_usd": market_cap,
                        "volume_24h_usd": volume,
                        "change_24h_pct": change,
                        "source_timestamp": meta.get("synced_at"),
                        "received_at": None,
                        "data_status": "aggregated_market_data" if not missing_fields else "partial_market_data",
                        "missing_fields": missing_fields,
                        "live_verified": False,
                    }
                    normalized.append(coin_row)
                    page_coins.append(coin_row)

                # Publish each fully validated page immediately. The frontend can
                # display the first 1,000 ranked identities while the remaining
                # pages load, and retain them if a later page fails.
                page_received_at = datetime.now(timezone.utc).isoformat()
                provider_page_timestamps.append({
                    "start": start,
                    "end": start + self.page_size,
                    "source_timestamp": page_source_timestamp,
                    "received_at": page_received_at,
                })
                for row in page_coins:
                    row["received_at"] = page_received_at
                with self._refresh_state_lock:
                    if self._refresh_status == "refreshing":
                        self._refresh_partial_coins.extend(page_coins)
                        self._refresh_partial_received_at = page_received_at
                        self._refresh_pages_completed = start // self.page_size + 1

            normalized.sort(key=lambda row: row["market_cap_rank"])
            if len({row["id"] for row in normalized}) != self.limit:
                raise CoinLoreDataError("CoinLore returned duplicate asset IDs in the Top 10,000 snapshot.")
            if len(normalized) != self.limit or [row["market_cap_rank"] for row in normalized] != list(range(1, self.limit + 1)):
                raise CoinLoreDataError("CoinLore rankings were incomplete, duplicated, or not ranked 1–10,000.")
            known_market_caps = [
                row["market_cap_usd"] for row in normalized
                if row["market_cap_usd"] is not None
            ]
            if any(known_market_caps[i] < known_market_caps[i + 1]
                   for i in range(len(known_market_caps) - 1)):
                raise CoinLoreDataError("CoinLore market-cap values did not descend with the reported ranks.")

            with self._refresh_state_lock:
                if self._refresh_status == "refreshing":
                    self._refresh_pages_completed = self.limit // self.page_size
            received_at = datetime.now(timezone.utc).isoformat()
            collection_finished_at = received_at
            for row in normalized:
                row["received_at"] = received_at
            distinct_provider_timestamps = set(provider_timestamps)
            if len(distinct_provider_timestamps) > 1:
                provider_timestamp_consistency = "mixed_provider_snapshots"
            elif len(provider_timestamps) != self.limit // self.page_size:
                provider_timestamp_consistency = "incomplete_provider_timestamps"
            else:
                provider_timestamp_consistency = "consistent_provider_snapshot"
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": f"{self.base_url}{self.endpoint}",
                "sort": "market_cap_desc",
                "quote_currency": "USD",
                "limit": self.limit,
                "received_at": received_at,
                "collection_started_at": collection_started_at,
                "collection_finished_at": collection_finished_at,
                "provider_timestamp": provider_timestamps[0] if provider_timestamps else None,
                "provider_timestamp_consistency": provider_timestamp_consistency,
                "provider_page_timestamps": provider_page_timestamps,
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "data_status": "aggregated_not_exchange_specific",
                "live_verified": False,
                "coins": normalized,
                "limitations": [
                    "CoinLore ranks and USD quotes are aggregated provider observations, not exchange-specific trades or executable liquidity.",
                    "Missing individual price, market-cap, volume or change fields remain null and do not remove an otherwise valid named asset.",
                    "CoinLore states market prices, market caps and volumes are refreshed every few minutes; each page's synced_at timestamp is preserved on its rows.",
                    "CoinLore documents free personal and commercial API use with visible attribution, no API key and no monthly quota; fair use recommends about one request per second and caching.",
                    "All rows remain live_verified=false because aggregated quotes are not venue-native latest trades.",
                ],
            }
            self._cache = (time.monotonic(), result)
            return result
