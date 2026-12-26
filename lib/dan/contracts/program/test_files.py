# codechi:test zit
import os
import socket
from contextlib import ExitStack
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
def make_special(files, monkeypatch):
    with ExitStack() as stack:
        def create(path, kind):
            if isinstance(files, FakeFiles):
                files.make_special(path, kind)
            elif kind == "fifo":
                os.mkfifo(path)
            else:
                monkeypatch.chdir(path.parent)
                stack.enter_context(socket.socket(socket.AF_UNIX)).bind(path.name)

        yield create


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


@pytest.fixture(params=["native", "memory"])
def marker(request, monkeypatch):
    from dan.adapters import backup
    from dan.fakes.files import FakeBackupMarker

    def configure(available, refused):
        if request.param == "memory":
            return FakeBackupMarker(available=available, refused=refused)

        class Services:
            def CFURLCreateFromFileSystemRepresentation(self, allocator, data, size, directory):
                assert allocator is None and len(data) == size and directory
                return data.decode()

            def CSBackupSetItemExcluded(self, url, exclude, by_path):
                assert exclude and not by_path
                return int(url in refused)

            def CFRelease(self, url):
                pass

        services = Services()
        monkeypatch.setattr(backup, "_API", (services, services) if available else False)
        return backup.mark

    return configure


@pytest.mark.parametrize("path", ["rel.txt", "d/x.txt"])
def test_relative_write_realpath(path):
    files = FakeFiles(clock=FakeClock())
    files.ensure_folder("d")
    files.write_text(path, "content")
    assert files.exists(files.realpath(path))
    assert files.read_text(files.realpath(path)) == "content"


@pytest.mark.parametrize("spelling", ["l", "./l", "/l"])
def test_fake_links_one_namespace(spelling):
    files = FakeFiles(clock=FakeClock())
    files.links["l"] = "/d"
    assert spelling in files.links
    assert files.links[spelling] == "/d"
    del files.links[spelling]
    assert not files.is_link("l")
