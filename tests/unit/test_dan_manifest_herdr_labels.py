# codechi:test zut
import pytest
from dan.manifest.herdr_labels import herdr_labels
from dan.manifest.tab import Tab


@pytest.mark.parametrize(
    "team,tab,expected",
    [
        ("team-one", "tab-one", {"herdr.space": "team-one", "herdr.tab": "team-one.tab-one"}),
        ("dan-2x", Tab.LEADS, {"herdr.space": "dan-2x", "herdr.tab": "dan-2x.Leads"}),
    ],
)
def test_herdr_labels(team, tab, expected):
    assert herdr_labels(team, tab) == expected
