# codechi:test zut
import pytest

from dan.ports.parent_walk import parent_walk


@pytest.mark.parametrize("parents,pid,expected", [
    pytest.param({5: 4, 4: 3, 3: 1, 1: 0}, 5, [4, 3, 1], id="chain"),
    pytest.param({5: 4, 4: 3, 3: 1, 1: 0}, 9, [], id="absent-pid"),
    pytest.param({5: 4}, 5, [4], id="parent-not-held"),
    pytest.param({5: 0}, 5, [], id="ppid-zero"),
    pytest.param({5: 4, 4: 6, 6: 5}, 5, [4, 6], id="cycle"),
])
def test_parent_walk(parents: dict[int, int], pid: int, expected: list[int]) -> None:
    assert parent_walk(parents, pid) == expected
