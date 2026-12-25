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
    pytest.param(["aaa\trefs/backup/zone/1.x/cli"],
                 ["aaa\trefs/backup/zone/1.x/cli"], ([], {}), id="zone-matching"),
    pytest.param(["aaa\trefs/backup/zone/1.x/cli"], [],
                 ([], {"refs/backup/zone/1.x/cli": "missing"}), id="zone-missing"),
    pytest.param(["bbb\trefs/backup/zone-replay/1.x/cli/base"],
                 ["bbb\trefs/backup/zone-replay/1.x/cli/base"], ([], {}), id="replay-matching"),
    pytest.param(["bbb\trefs/backup/zone-replay/1.x/cli/base"], [],
                 ([], {"refs/backup/zone-replay/1.x/cli/base": "missing"}), id="replay-missing"),
    pytest.param(["ccc\trefs/backup/checkpoint/a"], [],
                 ([], {"refs/backup/checkpoint/a": "missing"}), id="checkpoint-missing"),
    pytest.param(["ddd\trefs/backup/zone-replay/gitio/bc8e7d632"],
                 ["ddd\trefs/backup/zone-replay/gitio/bc8e7d632"], ([], {}), id="wuji-replay-matching"),
    pytest.param(["aaa\trefs/backup/zone/1.x/cli", "bbb\trefs/backup/zone-replay/1.x/cli/base",
                  "ccc\trefs/backup/ordinary"],
                 ["aaa\trefs/backup/zone/1.x/cli", "ccc\trefs/backup/ordinary"],
                 (["refs/backup/ordinary"], {"refs/backup/zone-replay/1.x/cli/base": "missing"}), id="mixed-ordinary"),
])
def test_sweep_plan(origin, private, expected):
    assert sweep_plan(origin, private) == expected
