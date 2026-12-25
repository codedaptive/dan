# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.backups import Backups


@pytest.fixture
def module():
    command = Backups(SimpleNamespace())
    return command


@pytest.mark.parametrize("v55", [False, True], ids=["v54", "v55"])
@pytest.mark.parametrize("branch", ["zone/cli", "zone/1.x/cli", "zone-replay/1.x/cli/b", "checkpoint/a"],
                         ids=["zone", "versioned-zone", "zone-replay", "checkpoint"])
def test_local_leftovers_hides_zone_heads(module, v55, branch):
    team = SimpleNamespace(m={"land": {"v55": v55}})
    assert module.local_leftovers(team, {branch: "a", "feature": "b"}, lambda b: False) == ["feature"]


def test_local_leftovers_excludes_ok_branches(module):
    team = SimpleNamespace(m={})
    assert module.local_leftovers(team, {"kept": "a", "other": "b"}, lambda b: b == "kept") == ["other"]


def test_local_leftovers_sorts_branches(module):
    team = SimpleNamespace(m={})
    assert module.local_leftovers(team, {"zeta": "a", "alpha": "b", "middle": "c"}, lambda b: False) == [
        "alpha", "middle", "zeta",
    ]
