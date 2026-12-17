# codechi:test zit
"""Direct checks of the bounded transcript reader at the file boundary."""
import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.team.read_tail import read_tail


@pytest.fixture
def files(tmp_path):
    return FakeFiles(tmp_path, clock=FakeClock())


@pytest.mark.parametrize("size,expected", [(0, []), (4, ["last"]), (100, ["first", "last"])])
def test_tail_byte_bound(tmp_path, files, size, expected):
    path = tmp_path / "transcript"
    files.write(path, b"first\nlast")
    assert read_tail(files, path, size) == expected


def test_tail_keeps_partial_edge_lines(tmp_path, files):
    path = tmp_path / "transcript"
    files.write(path, "prefix écut\nwhole\nunfinished".encode())
    assert read_tail(files, path, len(b"\xa9cut\nwhole\nunfinished")) == ["cut", "whole", "unfinished"]


def test_tail_unreadable(tmp_path, files):
    assert read_tail(files, tmp_path / "absent", 20) is None
    assert read_tail(files, tmp_path, 20) is None
