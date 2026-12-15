"""Test composition root. Contract modules see only their port and plain data."""

import pytest

from dan.adapters.clock import SystemClock
from dan.fakes.clock import FakeClock


@pytest.fixture(params=["system", "memory"])
def clock(request):
    if request.param == "system":
        return SystemClock()
    return FakeClock(1_700_000_000)
