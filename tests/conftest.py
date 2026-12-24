import pytest

from app import request_budget


@pytest.fixture(autouse=True)
def reset_process_local_request_budgets():
    """Keep process-global limiter state isolated between independent tests."""
    request_budget.REQUEST_BUDGET.reset()
    yield
    request_budget.REQUEST_BUDGET.reset()
