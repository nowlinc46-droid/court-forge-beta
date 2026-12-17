"""Shared pytest fixtures for cf2_tests."""
from __future__ import annotations

import pytest

from cf2 import main as cf2_main


@pytest.fixture(autouse=True)
def _reset_rate_limit_buckets():
    """Prevent cross-test rate-limit bleed while still letting rate-limit tests pass."""
    cf2_main._RATE_BUCKETS.clear()
    yield
    cf2_main._RATE_BUCKETS.clear()
