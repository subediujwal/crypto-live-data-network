"""Keep legacy adapter tests isolated from production provider-rights gates."""
import pytest

from app.provider_data_use import PROVIDER_CLEARANCE_ENV


@pytest.fixture(autouse=True)
def allow_provider_data_use_for_fake_transport_tests(monkeypatch):
    # Unit tests use deterministic fake transports; explicit policy tests override
    # individual flags to false and assert that no transport is reached.
    for env_var in PROVIDER_CLEARANCE_ENV.values():
        monkeypatch.setenv(env_var, "true")
