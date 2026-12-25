"""Signal route through FastAPI and the real Binance adapter; only HTTP is faked."""
import json
import math
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
STEPS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def close_price(index, direction):
    """A rising (or mirrored falling) wave that meets every directional rule."""
    return 1000 + direction * (index + 8 * math.sin(index * math.pi / 4))


def provider(monkeypatch, mutate=lambda interval, rows: rows, direction=1):
    now = int(datetime.now(timezone.utc).timestamp() * 1000)

    def http_get(url, timeout):
        parsed = urlparse(url)
        if parsed.path.endswith("/time"):
            body = {"serverTime": now}
        elif parsed.path.endswith("/trades"):
            body = [{"id": 1, "time": now, "price": str(close_price(58, direction)), "qty": "1"}]
        else:
            interval = parse_qs(parsed.query)["interval"][0]
            step = STEPS[interval]
            current = now - now % step
            rows = []
            for i in range(60):
                opened = current - (59 - i) * step
                close = close_price(i, direction)
                first = close - direction * 0.5
                rows.append([opened, str(first), str(max(first, close) + 1),
                             str(min(first, close) - 1), str(close),
                             "10", opened + step - 1, "1000", 5, "5", "500", "0"])
            body = mutate(interval, rows)
        return json.dumps(body).encode()

    monkeypatch.setattr(main.binance_adapter, "_http_get", http_get)
    monkeypatch.setattr(main.binance_adapter, "_server_time_cache_ms", None)


def signal(symbol):
    response = client.get(f"/api/v1/analysis/signal/{symbol}")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("symbol,direction,expected", [
    ("INTEGBUYUSDT", 1, "BUY"), ("INTEGSELLUSDT", -1, "SELL"),
])
def test_complete_evidence_produces_a_signal(monkeypatch, symbol, direction, expected):
    provider(monkeypatch, direction=direction)
    report = signal(symbol)
    assert report["signal"] == expected
    assert report["data_quality"]["candle_coverage"] == "complete"
    assert report["data_quality"]["trade_reference"] == "fresh_verified"


@pytest.mark.parametrize("symbol,mutate", [
    ("INTEGGAPUSDT", lambda interval, rows: rows[:30] + rows[31:] if interval == "4h" else rows),
    ("INTEGSHORTUSDT", lambda interval, rows: rows[-10:]),
])
def test_gapped_or_short_history_is_hold(monkeypatch, symbol, mutate):
    provider(monkeypatch, mutate)
    report = signal(symbol)
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["candle_coverage"] == "incomplete"
