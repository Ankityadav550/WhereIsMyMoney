from __future__ import annotations

import pytest

from backend import security


@pytest.fixture(autouse=True)
def _reset_auth_rate_limits():
    security.reset_rate_limits()
    yield
    security.reset_rate_limits()
