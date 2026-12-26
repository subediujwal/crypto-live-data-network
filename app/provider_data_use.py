"""Default-deny provider data-use clearance, independent of connectivity flags.

Public API reachability and working credentials do not establish permission to
fetch, cache, host, or relay provider data to third parties or AI services.
All flags default to false until the owner documents provider-specific clearance
for this exact deployment and use case.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderClearance:
    provider: str
    env_var: str
    cleared: bool


PROVIDER_CLEARANCE_ENV = {
    "binance": "BINANCE_SPOT_DATA_USE_CLEARED",
    "binance_futures": "BINANCE_USDM_FUTURES_DATA_USE_CLEARED",
    "coinbase": "COINBASE_DATA_USE_CLEARED",
    "bybit": "BYBIT_DATA_USE_CLEARED",
    "kraken": "KRAKEN_DATA_USE_CLEARED",
    "coinpaprika": "COINPAPRIKA_DATA_USE_CLEARED",
    "coinlore": "COINLORE_DATA_USE_CLEARED",
    "coingecko": "COINGECKO_DATA_USE_CLEARED",
}


class ProviderDataUseError(RuntimeError):
    """Raised when provider data use has not been explicitly cleared."""

    def __init__(self, provider: str):
        self.provider = provider
        self.status_code = 451
        self.clearance_state = "not_cleared"
        super().__init__(
            f"{provider} data use is blocked: provider-specific clearance is not enabled."
        )


def provider_clearance(provider: str) -> ProviderClearance:
    normalized = str(provider).strip().lower()
    env_var = PROVIDER_CLEARANCE_ENV.get(normalized)
    if env_var is None:
        raise ValueError(f"Unknown data provider: {provider}")
    cleared = os.getenv(env_var, "false").strip().lower() == "true"
    return ProviderClearance(normalized, env_var, cleared)


def is_provider_cleared(provider: str) -> bool:
    return provider_clearance(provider).cleared


def require_provider_clearance(provider: str, error_type=None) -> None:
    if not is_provider_cleared(provider):
        error = ProviderDataUseError(provider)
        if error_type is not None:
            raise error_type(str(error), status_code=451) from error
        raise error


def guarded_transport(provider: str, transport, error_type):
    """Guard the lowest outbound HTTP boundary, including background jobs."""
    def guarded(url: str, timeout: float):
        try:
            require_provider_clearance(provider)
        except ProviderDataUseError as exc:
            raise error_type(str(exc), status_code=451) from exc
        return transport(url, timeout)
    return guarded


def provider_clearance_report() -> dict:
    return {
        name: {
            "cleared": state.cleared,
            "state": "cleared" if state.cleared else "not_cleared",
            "environment_variable": state.env_var,
        }
        for name in PROVIDER_CLEARANCE_ENV
        for state in (provider_clearance(name),)
    }
