from fastapi.testclient import TestClient
import pytest

from app import main
from app.exchanges.coinlore import CoinLoreDataError


def test_coin_identity_resolve_endpoint_returns_exact_directory_match(monkeypatch):
    monkeypatch.setattr(
        main.coinlore_adapter,
        "resolve_directory_identity",
        lambda *, symbol, name: {
            "id": "48543",
            "name": "Solana",
            "symbol": "SOL",
            "match_count": 1,
            "catalogue_count": 12000,
            "catalogue_received_at": "2026-12-26T00:00:00+00:00",
            "identity_match": "exact_name_symbol_in_complete_catalogue",
        },
    )
    response = TestClient(main.app).get(
        "/api/v1/coins/resolve?symbol=SOL&name=Solana"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "48543"
    assert body["symbol"] == "SOL"
    assert body["name"] == "Solana"
    assert body["match_count"] == 1


def test_coin_identity_resolve_endpoint_fails_closed_when_no_exact_match(monkeypatch):
    def no_match(**_kwargs):
        raise ValueError("No CoinLore asset matches the exact name and symbol.")

    monkeypatch.setattr(main.coinlore_adapter, "resolve_directory_identity", no_match)
    response = TestClient(main.app).get(
        "/api/v1/coins/resolve?symbol=SOL&name=Not%20Solana"
    )
    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "asset_resolution_failed"


def test_coin_identity_resolve_endpoint_reports_upstream_unavailable(monkeypatch):
    def unavailable(**_kwargs):
        raise CoinLoreDataError("CoinLore catalogue unavailable", status_code=503)

    monkeypatch.setattr(main.coinlore_adapter, "resolve_directory_identity", unavailable)
    response = TestClient(main.app).get(
        "/api/v1/coins/resolve?symbol=SOL&name=Solana"
    )
    assert response.status_code == 503
    assert response.json()["detail"]["status"] == "unavailable"


def test_coin_identity_resolve_endpoint_validates_required_identity_fields():
    response = TestClient(main.app).get("/api/v1/coins/resolve?symbol=SOL")
    assert response.status_code == 422
