# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.init.plan import lane_start


def team(lab=False):
    """Team.target is the base for a lab, exchange otherwise."""
    return SimpleNamespace(base="main", integration="integration", exchange="exchange", lab=lab,
                           target="main" if lab else "exchange")


@pytest.mark.parametrize("v55,lab,lane,expected", [
    (True, False, {"ref": "feature"}, "feature"),
    (True, False, {}, "integration"),
    (True, False, {"ref": ""}, "integration"),
    (True, True, {}, "main"),
    (False, False, {}, "exchange"),
    (False, False, {"ref": "feature"}, "feature"),
], ids=["v55-ref", "v55-integration", "v55-empty-ref", "v55-lab", "off-exchange", "off-ref"])
def test_lane_start(v55, lab, lane, expected):
    config = team(lab=lab)
    config.m = {"land": {"v55": v55}}
    assert lane_start(config, lane) == expected
