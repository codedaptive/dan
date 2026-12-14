"""Direct checks of the bounded transcript reader at the file boundary."""
import pytest

from codeteam_read_tail import read_tail


@pytest.mark.parametrize("size,expected", [(0, []), (4, ["last"]), (100, ["first", "last"])])
def test_tail_byte_bound(tmp_path, size, expected):
    path = tmp_path / "transcript"
    path.write_bytes(b"first\nlast")
    assert read_tail(path, size) == expected


def test_tail_keeps_partial_edge_lines(tmp_path):
    path = tmp_path / "transcript"
    path.write_bytes("prefix écut\nwhole\nunfinished".encode())
    assert read_tail(path, len(b"\xa9cut\nwhole\nunfinished")) == ["cut", "whole", "unfinished"]


def test_tail_unreadable(tmp_path):
    assert read_tail(tmp_path / "absent", 20) is None
    assert read_tail(tmp_path, 20) is None
