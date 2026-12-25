# codechi:test zut
import pytest

from dan.manifest.staff import staff
from dan.manifest.team_seats import team_seats


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, ["orc"], id="no-assistants"),
    pytest.param({"assistants": [{"name": "Zed"}, {"name": "Amy", "external": True}, {"name": "Mid"}]},
                 ["orc", "Zed", "Amy", "Mid"], id="externals-in-order"),
    pytest.param({"assistants": [{"name": "A"}, {"name": "B"}, {"name": "A"}]},
                 ["orc", "A", "B"], id="repeated-name"),
    pytest.param({"assistants": [{"name": "orc"}, {"name": "Helper"}]},
                 ["orc", "orc", "Helper"], id="assistant-named-orc"),
])
def test_team_seats(manifest, expected):
    assert team_seats(manifest) == expected


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"assistants": [{"name": "Zed"}, {"name": "Amy"}, {"name": "Zed"}]},
                 ["orc", "Zed", "Amy"], id="managed-repeated"),
])
def test_team_seats_agrees_with_staff(manifest, expected):
    assert team_seats(manifest) == staff(manifest) == expected
