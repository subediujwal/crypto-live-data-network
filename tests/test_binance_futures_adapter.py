import json
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.binance_futures import BinanceUsdMFuturesAdapter


def _ms_now():
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def test_futures_mark_price_normalizes_fresh_mark_index_and_funding():
    payload={"symbol":"BTCUSDT","markPrice":"101.5","indexPrice":"101.2",
             "estimatedSettlePrice":"101.3","lastFundingRate":"0.0001",
             "interestRate":"0.0001","nextFundingTime":_ms_now()+3600000,"time":_ms_now()}
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_mark_price("btcusdt")
    assert result["mark_price"] == 101.5
    assert result["index_price"] == 101.2
    assert result["last_funding_rate"] == 0.0001
    assert result["live_verified"] is True
    assert result["data_status"] == "verified_recent_futures_mark_price"


def test_futures_mark_price_marks_old_source_timestamp_stale():
    payload={"symbol":"BTCUSDT","markPrice":"101.5","indexPrice":"101.2","time":_ms_now()-120000}
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_mark_price("BTCUSDT")
    assert result["live_verified"] is False
    assert result["data_status"] == "stale_futures_mark_price"


def test_funding_history_keeps_event_timestamps_and_rate_type():
    payload=[{"symbol":"BTCUSDT","fundingRate":"0.0001","fundingTime":_ms_now(),"markPrice":"100","rateType":"Regular"}]
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_funding_history("BTCUSDT",limit=10)
    assert result["record_count"] == 1
    assert result["records"][0]["funding_rate"] == 0.0001
    assert result["records"][0]["rate_type"] == "Regular"
    assert result["data_status"] == "historical_funding_rates"


def test_current_and_historical_open_interest_are_distinguished():
    def http_get(url,timeout):
        if "/fapi/v1/openInterest?" in url:
            return json.dumps({"symbol":"BTCUSDT","openInterest":"123.4","time":_ms_now()}).encode()
        return json.dumps([{"symbol":"BTCUSDT","sumOpenInterest":"120","sumOpenInterestValue":"120000","timestamp":_ms_now()}]).encode()
    adapter=BinanceUsdMFuturesAdapter(http_get=http_get)
    current=adapter.get_open_interest("BTCUSDT")
    history=adapter.get_open_interest_history("BTCUSDT",period="1h",limit=10)
    assert current["open_interest_contracts"] == 123.4
    assert current["live_verified"] is True
    assert history["records"][0]["sum_open_interest_value"] == 120000
    assert history["history_window_days"] == 30
    assert history["gaps_expected"] is True


def test_basis_history_uses_perpetual_contract_and_preserves_missing_annualized_rate():
    requested=[]
    def http_get(url,timeout):
        requested.append(url)
        return json.dumps([{"pair":"BTCUSDT","contractType":"PERPETUAL","basis":"10",
                            "basisRate":"0.001","annualizedBasisRate":"",
                            "futuresPrice":"110","indexPrice":"100","timestamp":_ms_now()}]).encode()
    adapter=BinanceUsdMFuturesAdapter(http_get=http_get)
    result=adapter.get_basis_history("BTCUSDT")
    query=parse_qs(urlparse(requested[0]).query)
    assert query["contractType"] == ["PERPETUAL"]
    assert result["records"][0]["basis"] == 10
    assert result["records"][0]["annualized_basis_rate"] is None


def test_futures_adapter_rejects_invalid_symbols_and_unbounded_limits():
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:b"[]")
    with pytest.raises(ValueError):
        adapter.get_mark_price("BTC/USDT")
    with pytest.raises(ValueError):
        adapter.get_funding_history("BTCUSDT",limit=201)
    with pytest.raises(ValueError):
        adapter.get_open_interest_history("BTCUSDT",period="2m")
    with pytest.raises(ValueError):
        adapter.get_basis_history("BTCUSDT",limit=501)


def test_futures_adapter_returns_structured_error_for_malformed_json():
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:b"{")
    with pytest.raises(ExchangeDataError):
        adapter.get_mark_price("BTCUSDT")


def test_futures_history_records_are_sorted_and_latest_timestamp_is_explicit():
    now = _ms_now()
    payload = [
        {"symbol":"BTCUSDT","fundingRate":"0.0002","fundingTime":now-3600000},
        {"symbol":"BTCUSDT","fundingRate":"0.0001","fundingTime":now-7200000},
    ]
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_funding_history("BTCUSDT",limit=10)
    assert result["history_order"] == "ascending"
    assert result["records"][0]["funding_rate"] == 0.0001
    assert result["source_timestamp"] == result["records"][-1]["funding_time"]


def test_open_interest_history_discards_negative_values_and_sorts():
    now = _ms_now()
    payload = [
        {"symbol":"BTCUSDT","sumOpenInterest":"12","sumOpenInterestValue":"1200","timestamp":now},
        {"symbol":"BTCUSDT","sumOpenInterest":"-1","sumOpenInterestValue":"100","timestamp":now-3600000},
        {"symbol":"BTCUSDT","sumOpenInterest":"10","sumOpenInterestValue":"1000","timestamp":now-7200000},
    ]
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_open_interest_history("BTCUSDT")
    assert [row["sum_open_interest"] for row in result["records"]] == [10, 12]
    assert result["source_timestamp"] == result["records"][-1]["timestamp"]


def test_basis_history_sorts_records_by_source_timestamp():
    now = _ms_now()
    payload = [
        {"pair":"BTCUSDT","basis":"2","basisRate":"0.002","timestamp":now},
        {"pair":"BTCUSDT","basis":"1","basisRate":"0.001","timestamp":now-300000},
    ]
    adapter=BinanceUsdMFuturesAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_basis_history("BTCUSDT")
    assert [row["basis"] for row in result["records"]] == [1, 2]
    assert result["source_timestamp"] == result["records"][-1]["timestamp"]
