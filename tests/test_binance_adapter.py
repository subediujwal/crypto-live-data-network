import json

import pytest

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError


def fake_response(payload):
    return lambda url, timeout: json.dumps(payload).encode("utf-8")


def test_get_price_preserves_exchange_source_and_does_not_claim_verified_live():
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "BTCUSDT", "price": "67234.12000000"})
    )

    result = adapter.get_price("btcusdt")

    assert result["exchange"] == "binance"
    assert result["symbol"] == "BTCUSDT"
    assert result["price"] == "67234.12000000"
    assert result["source"] == "Binance Spot public REST API"
    assert result["source_timestamp"] is None
    assert result["data_status"] == "unverified"
    assert result["live_verified"] is False
    assert result["fallback"] is None


def test_invalid_symbol_is_rejected_before_network_request():
    def should_not_run(url, timeout):
        raise AssertionError("Network must not be called for invalid symbols")

    adapter = BinanceSpotAdapter(http_get=should_not_run)

    with pytest.raises(ValueError):
        adapter.get_price("BTC/USDT")


def test_response_symbol_must_match_request():
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "ETHUSDT", "price": "3000"})
    )

    with pytest.raises(ExchangeDataError):
        adapter.get_price("BTCUSDT")


@pytest.mark.parametrize("price", ["0", "-1", "NaN", "Infinity", "not-a-price"])
def test_invalid_prices_are_rejected(price):
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "BTCUSDT", "price": price})
    )

    with pytest.raises(ExchangeDataError):
        adapter.get_price("BTCUSDT")


def test_rate_limit_error_is_propagated_without_retry_storm():
    def rate_limited(url, timeout):
        raise ExchangeDataError(
            "Binance rate limit or IP restriction response.",
            status_code=429,
            retry_after="2",
        )

    adapter = BinanceSpotAdapter(http_get=rate_limited)

    with pytest.raises(ExchangeDataError) as error:
        adapter.get_price("BTCUSDT")

    assert error.value.status_code == 429
    assert error.value.retry_after == "2"
