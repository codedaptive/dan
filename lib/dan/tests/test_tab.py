# codechi:test zut
import pytest

from dan.manifest.tab import Tab


@pytest.mark.parametrize(
    "member,expected",
    [
        pytest.param(Tab.ORC, "Orc", id="orc"),
        pytest.param(Tab.LEADS, "Leads", id="leads"),
        pytest.param(Tab.STAFF, "Staff", id="staff"),
        pytest.param(Tab.TEAM, "Team", id="team"),
    ],
)
def test_tab(member, expected):
    assert member == expected


def test_tab_members():
    assert {t.value for t in Tab} == {"Orc", "Leads", "Staff", "Team"}
