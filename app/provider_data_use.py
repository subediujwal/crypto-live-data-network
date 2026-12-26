"""Fail-closed provider data-use policy, separate from connectivity controls."""
from __future__ import annotations

import os


PROVIDER_DATA_USE_FLAGS = {
    "binance_spot": "BINANCE_SPOT_DATA_USE_CLEARED",
    "binance_futures": "BINANCE_USDM_FUTURES_DATA_USE_CLEARED",
    "coinbase": "COINBASE_DATA_USE_CLEARED",
    "bybit": "BYBIT_DATA_USE_CLEARED",
    "kraken": "KRAKEN_DATA_USE_CLEARED",
    "coinpaprika": "COINPAPRIKA_DATA_USE_CLEARED",
    "coinlore": "COINLORE_DATA_USE_CLEARED",
    "coingecko": "COINGECKO_DATA_USE_CLEARED",
}


def provider_data_use_cleared(provider: str) -> bool:
    """Return the explicit owner-configured data-use clearance flag."""
    try:
        flag = PROVIDER_DATA_USE_FLAGS[provider]
    except KeyError as exc:
        raise ValueError(f"Unknown provider data-use policy: {provider}") from exc
    return os.getenv(flag, "false").strip().lower() == "true"


def require_provider_data_use(provider: str, error_type):
    """Fail closed before a provider request or cached provider payload is used."""
    flag = PROVIDER_DATA_USE_FLAGS.get(provider)
    if flag is None:
        raise ValueError(f"Unknown provider data-use policy: {provider}")
    if not provider_data_use_cleared(provider):
        error = error_type(
            f"{provider} data-use clearance is not enabled. No provider request was made "
            "and no cached provider payload may be served.",
            status_code=451,
        )
        error.data_use_gate_blocked = True
        raise error


def provider_data_use_gate_status(provider: str) -> dict:
    """Expose gate state without disclosing credentials or implying legal advice."""
    flag = PROVIDER_DATA_USE_FLAGS.get(provider)
    if flag is None:
        raise ValueError(f"Unknown provider data-use policy: {provider}")
    return {
        "provider": provider,
        "gate_enforced": True,
        "clearance_enabled": provider_data_use_cleared(provider),
        "required_environment_variable": flag,
        "default": "false",
        "http_status_when_blocked": 451,
        "clearance_basis": "owner_attestation_only_not_verified_by_application",
    }
