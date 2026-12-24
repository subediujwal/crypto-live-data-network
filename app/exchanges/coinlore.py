"""Keyless CoinLore adapter for the Top-10,000 aggregated market directory.

CoinLore documents commercial and personal use with visible attribution, no
API key, no monthly quota, 100 records per page, and market snapshots refreshed
every few minutes. Requests are deliberately sequential and cached locally.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CoinLoreDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class CoinLoreAdapter:
    base_url = "https://api.coinlore.net/api/v2"
    endpoint = "/tickers/"
    source = "CoinLore API (aggregated market data)"
    limit = 10000
    page_size = 100
    cache_ttl_seconds = 300

    def __init__(self, http_get=None, timeout_seconds: float = 15.0, sleeper=None):
        self._http_get = http_get or self._default_http_get
        self._sleep = sleeper or time.sleep
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._cache: tuple[float, dict] | None = None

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
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinLoreDataError("Unable to reach the CoinLore API.") from exc

    @staticmethod
    def _number(value, field: str, *, required: bool = True):
        if value is None and not required:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise CoinLoreDataError(f"CoinLore returned invalid {field}.") from exc
        if not math.isfinite(number):
            raise CoinLoreDataError(f"CoinLore returned non-finite {field}.")
        return number

    def get_top_market_cap(self) -> dict:
        now = time.monotonic()
        with self._lock:
            if self._cache is not None and now - self._cache[0] < self.cache_ttl_seconds:
                cached = self._cache[1]
                return {**cached, "cache_status": "cached",
                        "cache_age_seconds": round(now - self._cache[0], 2)}

            normalized = []
            provider_timestamps = []
            for start in range(0, self.limit, self.page_size):
                if start:
                    self._sleep(1.0)
                query = urlencode({"start": start, "limit": self.page_size, "currency": "USD"})
                url = f"{self.base_url}{self.endpoint}?{query}"
                try:
                    payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
                except CoinLoreDataError:
                    raise
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise CoinLoreDataError("CoinLore returned malformed JSON.") from exc
                rows = payload.get("data") if isinstance(payload, dict) else None
                meta = payload.get("meta") if isinstance(payload, dict) else None
                if not isinstance(rows, list) or len(rows) != self.page_size:
                    raise CoinLoreDataError(f"CoinLore page at offset {start} did not return exactly 100 assets.")
                if not isinstance(meta, dict):
                    raise CoinLoreDataError("CoinLore response omitted pagination and timestamp metadata.")
                if meta.get("synced_at"):
                    provider_timestamps.append(meta["synced_at"])
                if start < self.limit - self.page_size and meta.get("next_start") != start + self.page_size:
                    raise CoinLoreDataError("CoinLore pagination sequence was incomplete.")
                if start == self.limit - self.page_size and meta.get("next_start") not in (None, self.limit):
                    raise CoinLoreDataError("CoinLore final page returned an unexpected next offset.")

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
                    if (asset_id is None or not str(asset_id).strip()
                            or not isinstance(name, str) or not name.strip()
                            or not isinstance(symbol, str) or not symbol.strip()):
                        raise CoinLoreDataError("CoinLore returned incomplete asset identity.")
                    price = self._number(item.get("price_usd"), "USD price")
                    market_cap = self._number(item.get("market_cap_usd"), "USD market cap")
                    change = self._number(item.get("percent_change_24h"), "24-hour change", required=False)
                    normalized.append({
                        "id": str(asset_id),
                        "name": name,
                        "symbol": symbol,
                        "market_cap_rank": directory_rank,
                        "provider_rank": provider_rank,
                        "price_usd": price,
                        "market_cap_usd": market_cap,
                        "volume_24h_usd": self._number(item.get("volume_24h_usd"), "24-hour volume", required=False),
                        "change_24h_pct": change,
                        "source_timestamp": meta.get("synced_at"),
                        "received_at": None,
                        "data_status": "aggregated_market_data",
                        "live_verified": False,
                    })

            normalized.sort(key=lambda row: row["market_cap_rank"])
            if len({row["id"] for row in normalized}) != self.limit:
                raise CoinLoreDataError("CoinLore returned duplicate asset IDs in the Top 10,000 snapshot.")
            if len(normalized) != self.limit or [row["market_cap_rank"] for row in normalized] != list(range(1, self.limit + 1)):
                raise CoinLoreDataError("CoinLore rankings were incomplete, duplicated, or not ranked 1–10,000.")
            if any(normalized[i]["market_cap_usd"] < normalized[i + 1]["market_cap_usd"] for i in range(len(normalized) - 1)):
                raise CoinLoreDataError("CoinLore market-cap values did not descend with the reported ranks.")

            received_at = datetime.now(timezone.utc).isoformat()
            for row in normalized:
                row["received_at"] = received_at
            result = {
                "schema_version": "1.0",
                "source": self.source,
                "source_url": f"{self.base_url}{self.endpoint}",
                "sort": "market_cap_desc",
                "quote_currency": "USD",
                "limit": self.limit,
                "received_at": received_at,
                "provider_timestamp": provider_timestamps[0] if provider_timestamps else None,
                "cache_status": "fresh",
                "cache_age_seconds": 0,
                "data_status": "aggregated_not_exchange_specific",
                "live_verified": False,
                "coins": normalized,
                "limitations": [
                    "CoinLore ranks and USD quotes are aggregated provider observations, not exchange-specific trades or executable liquidity.",
                    "CoinLore states market prices, market caps and volumes are refreshed every few minutes; each page's synced_at timestamp is preserved on its rows.",
                    "CoinLore documents free personal and commercial API use with visible attribution, no API key and no monthly quota; fair use recommends about one request per second and caching.",
                    "All rows remain live_verified=false because aggregated quotes are not venue-native latest trades.",
                ],
            }
            self._cache = (time.monotonic(), result)
            return result
