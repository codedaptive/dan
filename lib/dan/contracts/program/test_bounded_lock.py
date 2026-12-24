import pytest

from dan.adapters.clock import SystemClock
from dan.fakes.files import FakeFiles


@pytest.fixture
def lock_clock(files):
    return files.clock if isinstance(files, FakeFiles) else SystemClock()
