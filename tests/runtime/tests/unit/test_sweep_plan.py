# codechi:test zut
import pytest

from dan.runtime.sweep_plan import sweep_plan


@pytest.mark.parametrize("origin,private,expected", [
    pytest.param(["aaa\trefs/backup/z", "bbb\trefs/backup/a"],
                 ["bbb\trefs/backup/a", "aaa\trefs/backup/z"],
                 (["refs/backup/a", "refs/backup/z"], {}), id="match-sorted"),
    pytest.param(["aaa\trefs/backup/a"], [],
                 ([], {"refs/backup/a": "missing"}), id="missing"),
    pytest.param(["aaa\trefs/backup/a"], ["bbb\trefs/backup/a"],
                 ([], {"refs/backup/a": "differs"}), id="differs"),
    pytest.param(["aaa\trefs/backup/a", "bbb\trefs/backup/a^{}"],
                 ["aaa\trefs/backup/a", "ccc\trefs/backup/a^{}"],
                 (["refs/backup/a"], {}), id="peel-ignored"),
    pytest.param([], ["aaa\trefs/backup/a"], ([], {}), id="empty-origin"),
])
def test_sweep_plan(origin, private, expected):
    assert sweep_plan(origin, private) == expected
