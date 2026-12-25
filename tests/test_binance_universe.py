import pytest

from app.scanner.universe import build_binance_spot_usdt_universe


def market(symbol, base, quote="USDT", status="TRADING", spot=True):
    return {
        "symbol": symbol,
        "baseAsset": base,
        "quoteAsset": quote,
        "status": status,
        "isSpotTradingAllowed": spot,
    }


def test_universe_discovers_all_eligible_spot_usdt_pairs_without_hardcoded_allowlist():
    payload = {"symbols": [
        market("BTCUSDT", "BTC"),
        market("NEWTOKENUSDT", "NEWTOKEN"),
        market("ETHUSDT", "ETH"),
    ]}
    result = build_binance_spot_usdt_universe(payload)
    assert [row["symbol"] for row in result["eligible_symbols"]] == [
        "BTCUSDT", "ETHUSDT", "NEWTOKENUSDT"
    ]
    assert result["eligible_count"] == 3
    assert result["live_verified"] is False


def test_universe_excludes_inactive_non_usdt_and_spot_restricted_markets():
    payload = {"symbols": [
        market("OLDUSDT", "OLD", status="BREAK"),
        market("BTCBTC", "BTC", quote="BTC"),
        market("MARGINUSDT", "MARGIN", spot=False),
    ]}
    result = build_binance_spot_usdt_universe(payload)
    assert result["eligible_symbols"] == []
    assert {row["reason"] for row in result["excluded_symbols"]} == {
        "not_trading", "not_usdt_quoted", "spot_trading_not_permitted"
    }


def test_universe_excludes_known_leveraged_tokens_and_duplicate_symbols():
    payload = {"symbols": [
        market("BTCUPUSDT", "BTCUP"),
        market("BTCUSDT", "BTC"),
        market("BTCUSDT", "BTC"),
    ]}
    result = build_binance_spot_usdt_universe(payload)
    assert [row["symbol"] for row in result["eligible_symbols"]] == ["BTCUSDT"]
    assert {row["reason"] for row in result["excluded_symbols"]} == {
        "leveraged_token_suffix", "duplicate_symbol"
    }


@pytest.mark.parametrize("payload", [None, [], {}, {"symbols": None}, {"symbols": {}}])
def test_universe_rejects_malformed_exchange_info(payload):
    with pytest.raises(ValueError):
        build_binance_spot_usdt_universe(payload)


def test_universe_excludes_malformed_records_and_invalid_symbols():
    result = build_binance_spot_usdt_universe({
        "symbols": [None, market("BTC/USDT", "BTC"), market("ETHUSDT", "ETH")]
    })
    assert [row["symbol"] for row in result["eligible_symbols"]] == ["ETHUSDT"]
    assert {row["reason"] for row in result["excluded_symbols"]} == {
        "malformed_symbol_record", "invalid_symbol"
    }
