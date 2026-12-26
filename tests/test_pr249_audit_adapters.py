"""Regressions from the PR #249 audit: owner gate and provider cooldown handling.

Standard-library only modules; no network access.
"""
import asyncio
from email.message import Message
from urllib.error import HTTPError

import pytest

from app.exchanges import binance
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.binance_futures_research import (
    BinanceFuturesResearchAdapter,
    BinanceFuturesResearchError,
)
from app.security import AccessControlMiddleware

SECRET = "test-scanner-session-secret-with-more-than-32-characters"
PASSWORD = "test-owner-password-that-is-long-enough"


@pytest.fixture(autouse=True)
def cleared(monkeypatch):
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "true")


# FastAPI parses all of these as force=True, so the middleware must as well.
@pytest.mark.parametrize("value", ["1", "true", "t", "yes", "y", "on", "T", "Y"])
def test_every_truthy_force_value_requires_owner_session(monkeypatch, value):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", PASSWORD)
    messages = []

    async def downstream(scope, receive, send):
        raise AssertionError("anonymous forced refresh reached the application")

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http", "method": "GET", "path": "/api/v1/research/hourly/latest",
        "query_string": f"force={value}".encode(), "headers": [],
    }
    asyncio.run(AccessControlMiddleware(downstream)(scope, None, send))
    assert messages[0]["status"] == 401


@pytest.mark.parametrize(
    ("adapter_class", "error_class", "call"),
    [
        (BinanceSpotAdapter, ExchangeDataError, lambda a: a.get_price("BTCUSDT")),
        (BinanceFuturesResearchAdapter, BinanceFuturesResearchError,
         lambda a: a._get_json("/fapi/v1/time")),
    ],
)
def test_three_day_ban_is_not_shortened(adapter_class, error_class, call):
    def banned(url, timeout):
        raise error_class("banned", status_code=418, retry_after="259200")

    with pytest.raises(error_class) as error:
        call(adapter_class(http_get=banned))
    assert error.value.retry_after == "259200"


@pytest.mark.parametrize("status", [403, 451])
def test_spot_keeps_upstream_retry_after_on_access_restriction(monkeypatch, status):
    headers = Message()
    headers["Retry-After"] = "900"

    def refused(request, timeout):
        raise HTTPError(request.full_url, status, "refused", headers, None)

    monkeypatch.setattr(binance, "urlopen", refused)
    with pytest.raises(ExchangeDataError) as error:
        BinanceSpotAdapter().get_price("BTCUSDT")
    assert error.value.retry_after == "900"
