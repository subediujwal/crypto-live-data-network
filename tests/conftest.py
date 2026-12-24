import pytest


@pytest.fixture(autouse=True)
def reset_process_local_request_budgets():
    """Keep route-budget tests isolated while preserving within-test sharing."""
    from app.main import _REQUEST_BUDGETS

    for bucket in _REQUEST_BUDGETS.values():
        bucket.reset()
