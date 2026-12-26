import asyncio
import json

from app.request_budget import GlobalRequestBudgetMiddleware, GlobalRequestBudgetRule, client_key


async def _ok(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"{}"})


def _middleware():
    return GlobalRequestBudgetMiddleware(_ok, rules=(GlobalRequestBudgetRule("data", "/data", 4, 60),))


def _call(middleware, address):
    sent = []

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": "GET", "path": "/data",
             "headers": [(b"cf-connecting-ip", address.encode())]}
    asyncio.run(middleware(scope, None, send))
    return sent[0]["status"], json.loads(sent[1]["body"])


def test_one_client_cannot_exhaust_the_shared_budget(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "cf-connecting-ip")
    middleware = _middleware()
    statuses = [_call(middleware, "192.0.2.1")[0] for _ in range(10)]

    assert statuses == [200, 200] + [429] * 8
    assert _call(middleware, "192.0.2.1")[1]["scope"] == "this_client"
    assert _call(middleware, "192.0.2.2")[0] == 200


def test_shared_cap_still_applies_across_clients(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "cf-connecting-ip")
    middleware = _middleware()
    for address in ("192.0.2.1", "192.0.2.2"):
        assert [_call(middleware, address)[0] for _ in range(2)] == [200, 200]

    status, body = _call(middleware, "192.0.2.3")
    assert status == 429
    assert body["scope"] == "all_visitors_on_this_instance"


def test_header_is_ignored_unless_configured(monkeypatch):
    monkeypatch.delenv("CLIENT_IP_HEADER", raising=False)
    middleware = _middleware()
    assert [_call(middleware, "192.0.2.1")[0] for _ in range(4)] == [200] * 4


def test_client_key_normalises_ipv6_and_rejects_bad_values(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "cf-connecting-ip")

    def key(*values):
        return client_key({"headers": [(b"cf-connecting-ip", v.encode()) for v in values]})

    assert key("2001:db8::1") == key("2001:db8::ffff") == "2001:db8::/64"
    assert key("::ffff:192.0.2.1") == "192.0.2.1"
    assert key("not-an-ip") is None
    assert key("192.0.2.1, 192.0.2.2") is None
    assert key("192.0.2.1", "192.0.2.2") is None
    assert key() is None
