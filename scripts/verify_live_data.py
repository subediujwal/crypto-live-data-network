#!/usr/bin/env python3
"""Check that a deployed API returns current data that agrees with the exchange.

    python scripts/verify_live_data.py https://your-api.onrender.com [--exchange binance]

Takes two snapshots, judges freshness with THIS machine's clock and compares the
price with the exchange's own public endpoint. Exit 0 only if every check passes.
For private mode set APP_ACCESS_USERNAME and APP_ACCESS_PASSWORD.
"""
import argparse
import base64
import json
import os
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

DIRECT = {
    "binance": ("BTCUSDT", "https://data-api.binance.vision/api/v3/trades?symbol={s}&limit=1",
                lambda d: float(d[-1]["price"])),
    "bybit": ("BTCUSDT", "https://api.bybit.com/v5/market/recent-trade?category=spot&symbol={s}&limit=1",
              lambda d: float(d["result"]["list"][0]["price"])),
    "coinbase": ("BTC-USD", "https://api.coinbase.com/api/v3/brokerage/market/products/{s}/ticker?limit=1",
                 lambda d: float(d["trades"][0]["price"])),
}


def fetch(url, auth=None):
    headers = {"User-Agent": "CryptoLiveDataNetwork-verify/1.0"}
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()
    with urlopen(Request(url, headers=headers), timeout=90) as response:  # 90s covers a cold start
        return json.load(response)


def age_seconds(stamp):
    return (datetime.now(timezone.utc) - datetime.fromisoformat(stamp.replace("Z", "+00:00"))).total_seconds()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base_url")
    parser.add_argument("--exchange", choices=DIRECT, default="binance")
    parser.add_argument("--wait", type=float, default=10)
    args = parser.parse_args()
    symbol, direct_url, direct_price = DIRECT[args.exchange]
    url = f"{args.base_url.rstrip('/')}/api/v1/ai/snapshot/{args.exchange}/{symbol}?interval=1m&candles=20"
    password = os.getenv("APP_ACCESS_PASSWORD")
    auth = f"{os.getenv('APP_ACCESS_USERNAME', 'owner')}:{password}" if password else None
    failures = 0

    def check(label, ok, detail=""):
        nonlocal failures
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label} {detail}")

    try:
        first = fetch(url, auth)
        time.sleep(args.wait)
        second = fetch(url, auth)
    except (HTTPError, OSError, ValueError) as exc:
        print(f"FAIL  could not read the API: {exc}")
        return 1
    for name, snap in (("first", first), ("second", second)):
        trade = snap.get("last_trade") or {}
        check(f"{name}: status is live", snap.get("status") == "live", f"(got {snap.get('status')}, errors {snap.get('errors')})")
        if trade:
            age = age_seconds(trade["event_time"])
            check(f"{name}: trade under 60s old by this clock", -5 <= age <= 60, f"({age:.1f}s)")
    check("data advanced between reads", (first.get("last_trade") or {}).get("trade_id")
          != (second.get("last_trade") or {}).get("trade_id"))
    try:
        direct = direct_price(fetch(direct_url.format(s=symbol)))
        ours = float(second["last_trade"]["price"])
        difference = abs(ours - direct) / direct
        check("price within 0.5% of the exchange", difference <= 0.005, f"(api {ours}, exchange {direct})")
    except (HTTPError, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        check("cross-check against the exchange", False, f"(not possible from here: {exc})")
    print("RESULT:", "VERIFIED" if not failures else f"NOT VERIFIED ({failures} failed)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
