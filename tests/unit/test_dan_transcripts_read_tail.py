# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.transcripts.read_tail import read_tail

ROOT = Path("/transcripts")


def _files(data=None):
    files = FakeFiles(ROOT, clock=FakeClock())
    if data is not None:
        files.write(ROOT / "transcript", data)
    return files


@pytest.mark.parametrize("data,path,size,expected", [
    (b"first\nlast", ROOT / "transcript", 0, []),
    (b"first\nlast", ROOT / "transcript", 4, ["last"]),
    (b"first\nlast", ROOT / "transcript", 100, ["first", "last"]),
    ("prefix écut\nwhole\nunfinished".encode(), ROOT / "transcript",
     len(b"\xa9cut\nwhole\nunfinished"), ["cut", "whole", "unfinished"]),
    (None, ROOT / "absent", 20, None),
    (None, ROOT, 20, None),
])
def test_read_tail(data, path, size, expected):
    assert read_tail(_files(data), path, size) == expected
