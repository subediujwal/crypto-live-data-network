import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.coinbase import CoinbaseAdapter
from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError
from app.exchanges.cooldown import RateLimitCooldown
from app.exchanges.kraken import KrakenAdapter


@pytest.mark.parametrize("adapter_class, error_class, request_data", [
    (CoinbaseAdapter, ExchangeDataError, lambda a: a.get_recent_trade("BTC-USD")),
    (KrakenAdapter, ExchangeDataError, lambda a: a.get_ticker("XBTUSD")),
    (CoinPaprikaAdapter, CoinPaprikaDataError, lambda a: a.get_top_market_cap()),
])
def test_rate_limited_provider_is_not_called_again(adapter_class, error_class, request_data):
    calls = []

    def rate_limited(url, timeout):
        calls.append(url)
        raise error_class("HTTP 429", status_code=429)

    adapter = adapter_class(http_get=rate_limited)
    for _ in range(3):
        with pytest.raises(error_class) as caught:
            request_data(adapter)
        assert caught.value.status_code == 429

    assert len(calls) == 1
    assert int(caught.value.retry_after) > 0


def test_cooldown_expires_and_other_errors_do_not_start_it():
    now, calls = [0.0], []
    gate = RateLimitCooldown(clock=lambda: now[0])

    def run(status, retry_after=None):
        def fetch():
            calls.append(status)
            raise ExchangeDataError("x", status_code=status, retry_after=retry_after)
        with pytest.raises(ExchangeDataError):
            gate.call(fetch, lambda wait: ExchangeDataError("blocked", status_code=429, retry_after=wait))

    run(500)
    run(500)
    run(429, "20")
    run(429)
    assert calls == [500, 500, 429]
    now[0] = 21.0
    run(500)
    assert calls[-1] == 500 and len(calls) == 4
