from threading import Timer
from time import monotonic

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


@pytest.fixture
def record_folder(tmp_path):
    # Failed replacement of this directory still stages inside tmp_path.
    return tmp_path / "records"


@pytest.fixture(params=["disk", "memory"])
def files(request, record_folder):
    if request.param == "disk":
        record_folder.mkdir()
        return LocalFiles()
    return FakeFiles(record_folder, clock=FakeClock())


@pytest.fixture
def wait_clock(files):
    """Measure waits and release a held lock on the corresponding timeline."""
    if isinstance(files, FakeFiles):
        yield files.clock.monotonic, files.clock.call_later
        return
    timers = []

    def call_later(seconds, action):
        timer = Timer(seconds, action)
        timers.append(timer)
        timer.start()

    yield monotonic, call_later
    for timer in timers:
        timer.join()
