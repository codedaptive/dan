# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.patrol import Patrol


@pytest.mark.parametrize("manifest,expected,forbidden", [
    pytest.param({"land": {"enabled": True}},
                 "copied to refs/backup/* on GitHub, never pushed to its branches", None, id="landing"),
    pytest.param({}, ", live work's get pushed.", "refs/backup", id="non-landing"),
])
def test_patrol_preamble_landing_backup_policy(manifest, expected, forbidden):
    preamble = Patrol(SimpleNamespace()).patrol_preamble(SimpleNamespace(m=manifest))
    assert expected in preamble
    if forbidden is not None:
        assert forbidden not in preamble
