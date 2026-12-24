# codechi:test zut
from datetime import datetime
from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.link_log import link_log


def test_link_log():
    clock = FakeClock(datetime(2026, 12, 22, 10, 15).timestamp())
    files = FakeFiles(clock=clock)
    path = Path('/channel/nested/link.log')
    expected = '2026-12-22 10:15 | orc | NOTE creator | hello\n'

    assert link_log(files, clock, path, 'orc', 'NOTE', 'creator', 'hello') == expected
    assert files.read_text(path) == expected
    assert link_log(files, clock, path, 'orc', 'NOTE', 'creator', 'hello') == expected
    assert files.read_text(path) == expected + expected
