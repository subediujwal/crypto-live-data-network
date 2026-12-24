"""CoinMarketCap Pro API adapter for a licensed Top-1,000 market-cap directory.

The API key is server-side only. A 20-minute successful-response cache keeps the
Basic plan's monthly credit allowance under control (1,000 rows cost 4 credits
per listings request according to CMC's endpoint documentation).
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CoinMarketCapDataError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, setup: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.setup = setup


class CoinMarketCapAdapter:
    base_url = "https://pro-api.coinmarketcap.com"
    endpoint = "/v3/cryptocurrency/listings/latest"
    source = "CoinMarketCap API (aggregated market data)"
    limit = 1000
    cache_ttl_seconds = 1200

    def __init__(self, http_get=None, api_key: str | None = None, timeout_seconds: float = 15.0):
        self._http_get = http_get or self._default_http_get
        self._api_key = api_key if api_key is not None else os.getenv("CMC_PRO_API_KEY", "")
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._cache: tuple[float, dict] | None = None

    def _default_http_get(self, url: str, timeout: float) -> bytes:
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "CryptoLiveDataNetwork/1.0",
            "X-CMC_PRO_API_KEY": self._api_key,
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as exc:
            raise CoinMarketCapDataError(
                f"CoinMarketCap returned HTTP {exc.code}. Check the API key, plan access and rate limits.",
                status_code=exc.code,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise CoinMarketCapDataError("Unable to reach the CoinMarketCap API.") from exc

    def get_top_market_cap(self) -> dict:
        if not self._api_key:
            raise CoinMarketCapDataError(
                "Top-1,000 rankings need a CoinMarketCap API key.",
                setup="Create a free CoinMarketCap Basic API key, accept the applicable API terms for this website, then add it to Render as CMC_PRO_API_KEY. Never put the key in GitHub or frontend code.",
            )
        now = time.monotonic()
        with self._lock:
            if self._cache is not None and now - self._cache[0] < self.cache_ttl_seconds:
                cached = self._cache[1]
                return {**cached, "cache_status": "cached",
                        "cache_age_seconds": round(now - self._cache[0], 2)}
            query = urlencode({
                "start": 1, "limit": self.limit, "convert": "USD",
                "sort": "market_cap", "sort_dir": "desc",
            })
            url = f"{self.base_url}{self.endpoint}?{query}"
            try:
                payload = json.loads(self._http_get(url, self.timeout_seconds).decode("utf-8"))
            except CoinMarketCapDataError:
                raise
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise CoinMarketCapDataError("CoinMarketCap returned malformed JSON.") from exc
            rows = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(rows, list) or len(rows) != self.limit:
                raise CoinMarketCapDataError("CoinMarketCap did not return exactly 1,000 ranked assets.")
            received_at = datetime.now(timezone.utc).isoformat()
            normalized = []
            for item in rows:
                if not isinstance(item, dict) or not isinstance(item.get("id"), int):
                    raise CoinMarketCapDataError("CoinMarketCap returned an invalid asset row.")
                quotes = item.get("quote")
                usd = quotes[0] if isinstance(quotes, list) and quotes else {}
                if not isinstance(usd, dict):
                    raise CoinMarketCapDataError("CoinMarketCap returned invalid USD quote data.")
                rank = item.get("cmc_rank")
                market_cap = usd.get("market_cap")
                price = usd.get("price")
                if (not isinstance(rank, int)
                        or not isinstance(item.get("name"), str) or not item["name"].strip()
                        or not isinstance(item.get("symbol"), str) or not item["symbol"].strip()
                        or not isinstance(market_cap, (int, float)) or not math.isfinite(market_cap)
                        or not isinstance(price, (int, float)) or not math.isfinite(price)):
                    raise CoinMarketCapDataError("CoinMarketCap returned incomplete or non-finite rank, identity, price or market-cap data.")
                normalized.append({
                    "id": item["id"], "name": item.get("name"), "symbol": item.get("symbol"),
                    "market_cap_rank": rank, "price_usd": price, "market_cap_usd": market_cap,
                    "volume_24h_usd": usd.get("volume_24h"),
                    "change_24h_pct": usd.get("percent_change_24h"),
                    "source_timestamp": usd.get("last_updated") or item.get("last_updated"),
                    "received_at": received_at, "data_status": "aggregated_market_data",
                    "live_verified": False,
                })
            normalized.sort(key=lambda row: row["market_cap_rank"])
            if [row["market_cap_rank"] for row in normalized] != list(range(1, self.limit + 1)):
                raise CoinMarketCapDataError("CoinMarketCap rankings were incomplete or duplicated.")
            status = payload.get("status", {}) if isinstance(payload, dict) else {}
            result = {
                "schema_version": "1.0", "source": self.source,
                "source_url": f"{self.base_url}{self.endpoint}",
                "sort": "market_cap_desc", "quote_currency": "USD", "limit": self.limit,
                "received_at": received_at, "provider_timestamp": status.get("timestamp"),
                "provider_credit_count": status.get("credit_count"),
                "cache_status": "fresh", "cache_age_seconds": 0,
                "data_status": "aggregated_not_exchange_specific", "live_verified": False,
                "coins": normalized,
                "limitations": [
                    "CoinMarketCap ranks and USD quotes are aggregated provider observations, not exchange-specific trades or executable liquidity.",
                    "Source update frequency is 5 seconds for ranks 1–500 and 15 seconds for lower-ranked assets; this dashboard refreshes at a quota-conscious 20-minute interval.",
                    "The free Basic plan currently lists 15,000 monthly credits; a 1,000-row listings request costs 4 credits.",
                    "Use only under the applicable CoinMarketCap API terms; data may be displayed as part of this website, not as a standalone data feed.",
                    "All rows remain live_verified=false because aggregated quotes are not venue-native latest trades.",
                ],
            }
            self._cache = (time.monotonic(), result)
            return result
