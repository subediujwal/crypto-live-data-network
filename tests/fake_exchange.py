"""SIMULATED exchange responses, fed through the real adapters. Not market data."""
import json
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from app.ai_snapshot import SnapshotService
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.bybit import BybitAdapter
from app.exchanges.coinbase import CoinbaseAdapter

_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400,
            "1": 60, "5": 300, "15": 900, "60": 3600, "240": 14400, "D": 86400,
            "ONE_MINUTE": 60, "FIVE_MINUTE": 300, "FIFTEEN_MINUTE": 900, "ONE_HOUR": 3600,
            "FOUR_HOUR": 14400, "ONE_DAY": 86400}


def make_service(*, trade_age=1.0, candle_lag=0, gap=False, fail=()):
    def get(url, timeout):
        parsed = urlparse(url)
        path, query = parsed.path, {k: v[0] for k, v in parse_qs(parsed.query).items()}
        now = time.time()
        kind = ("time" if path.endswith("/time") and "v5" not in path else
                "trade" if path.endswith(("/trades", "/recent-trade", "/ticker")) else "candles")
        if kind in fail:
            raise ExchangeDataError("Simulated refusal.", status_code=451)
        event = now - trade_age
        if kind == "time":
            return json.dumps({"serverTime": int(now * 1000)}).encode()
        if kind == "trade":
            if "bybit" in url:
                body = {"retCode": 0, "result": {"list": [{
                    "execId": "1", "symbol": query["symbol"], "price": "10.5", "size": "1",
                    "side": "Buy", "time": str(int(event * 1000))}]}}
            elif "coinbase" in url:
                body = {"trades": [{"trade_id": "1", "product_id": path.split("/")[-2], "price": "10.5",
                                    "size": "1", "time": datetime.fromtimestamp(event, timezone.utc).isoformat()}]}
            else:
                body = [{"id": 1, "price": "10.5", "qty": "1", "time": int(event * 1000)}]
            return json.dumps(body).encode()
        seconds = _SECONDS[query.get("interval") or query["granularity"]]
        count = int(query.get("limit", 60))
        newest = int(now // seconds) * seconds - candle_lag * seconds
        starts = [newest - (count - 1 - i) * seconds for i in range(count)]
        if gap:
            starts = [s - seconds if i < count // 2 else s for i, s in enumerate(starts)]
        if "bybit" in url:
            rows = [[str(s * 1000), "10", "11", "9", "10.5", "5", "50"] for s in reversed(starts)]
            return json.dumps({"retCode": 0, "time": int(now * 1000), "result": {"list": rows}}).encode()
        if "coinbase" in url:
            return json.dumps({"candles": [{"start": str(s), "open": "10", "high": "11", "low": "9",
                                            "close": "10.5", "volume": "5"} for s in starts]}).encode()
        return json.dumps([[s * 1000, "10", "11", "9", "10.5", "5", (s + seconds) * 1000 - 1,
                            "50", 3, "2", "20"] for s in starts]).encode()

    return SnapshotService(binance=BinanceSpotAdapter(http_get=get), bybit=BybitAdapter(http_get=get),
                           coinbase=CoinbaseAdapter(http_get=get))
