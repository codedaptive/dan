# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.init.plan import lane_start


def team(lab=False):
    """Team.target is the base for a lab, exchange otherwise."""
    return SimpleNamespace(base="main", integration="integration", exchange="exchange", lab=lab,
                           target="main" if lab else "exchange")


@pytest.mark.parametrize("land,lab,lane,expected", [
    ({"v55": True}, False, {"ref": "feature"}, "feature"),
    ({"v55": True}, False, {}, "integration"),
    ({"enabled": True}, False, {}, "integration"),
    ({"v55": True}, False, {"ref": ""}, "integration"),
    ({"v55": True}, True, {}, "main"),
    ({"v55": False}, False, {}, "exchange"),
    ({"v55": False}, False, {"ref": "feature"}, "feature"),
], ids=["v55-ref", "v55-integration", "enabled-integration", "v55-empty-ref", "v55-lab", "off-exchange", "off-ref"])
def test_lane_start(land, lab, lane, expected):
    config = team(lab=lab)
    config.m = {"land": land}
    assert lane_start(config, lane) == expected
