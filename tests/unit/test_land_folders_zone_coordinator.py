from types import SimpleNamespace

import pytest

from dan.landing.folders.coordinators import zone_coordinator


@pytest.mark.parametrize(
    ("zone", "land", "expected"),
    [
        pytest.param("land", {}, "Coordinator-land", id="lane"),
        pytest.param("orc", {}, "orc", id="orc-default"),
        pytest.param("orc", {"orchestrator": "Orc-Land"}, "Orc-Land", id="orc-configured"),
        pytest.param("docs:some-request", {}, "orc", id="docs"),
        pytest.param("ghost", {}, "Coordinator-ghost", id="unknown"),
    ],
)
def test_zone_coordinator(zone, land, expected):
    manifest = {
        "product": "dan2x", "orc_name": "Orc-Named", "land": land,
        "lanes": [{"name": "land", "path": "lib/dan/landing"},
                  {"name": "shared", "path": "lib/dan/seat"}],
    }
    team = SimpleNamespace(m=manifest, zones={"land": ["lib/dan/landing"], "shared": ["lib/dan/seat"]},
                           c=lambda key, default: land.get(key, default))
    assert zone_coordinator(team, zone) == expected
