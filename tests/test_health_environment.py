import pytest

from app.main import health


def test_render_environment_defaults_to_production(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("APP_ENV", raising=False)

    assert health()["environment"] == "production"


def test_local_environment_defaults_to_development(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)

    assert health()["environment"] == "development"


def test_explicit_environment_overrides_runtime_default(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("APP_ENV", "staging")

    assert health()["environment"] == "staging"
