# codechi:test zut
import pytest

from dan.paths.is_zone_head import ZONE_HEAD_PREFIXES, is_zone_head


@pytest.mark.parametrize("branch,expected", [
    ("zone/x", True),
    ("zone/1.x/cli", True),
    ("zone-replay/gitio/bc8e7d632", True),
    ("checkpoint/a", True),
    ("worktree-x", False),
    ("req/shared/a", False),
    ("main", False),
    ("zone", False),
    ("zonex/a", False),
    ("", False),
])
def test_is_zone_head(branch, expected):
    assert is_zone_head(branch) is expected


def test_zone_head_prefixes():
    assert ZONE_HEAD_PREFIXES == ("zone/", "zone-replay/", "checkpoint/")
