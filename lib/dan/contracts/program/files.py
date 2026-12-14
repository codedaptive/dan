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
def files(request, record_folder, monkeypatch):
    monkeypatch.setenv("HOME", str(record_folder))
    if request.param == "disk":
        record_folder.mkdir()
        return LocalFiles()
    return FakeFiles(record_folder, clock=FakeClock(), home=record_folder)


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


@pytest.fixture
def make_link(files):
    return files.symlink if isinstance(files, FakeFiles) else lambda name, target: name.symlink_to(target)


@pytest.fixture
def folder_link(make_link, record_folder):
    link = record_folder / "cycle"
    make_link(link, record_folder)
    return link


@pytest.fixture
def record_link(files, record_folder, make_link):
    target, link = record_folder / "target", record_folder / "link"
    files.write_text(target, "first")
    make_link(link, target)
    return link, target
