# codechi:test zut
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.manifest.tab import Tab
from dan.seat.start_seat import start_seat


@pytest.mark.parametrize("team, tab, label, bare", [
    ("team-one", "tab-one", "team-one.tab-one", "tab-one"),
    ("dan-2x", Tab.LEADS, "dan-2x.Leads", "Leads"),
])
def test_start_seat(team, tab, label, bare):
    terminals = FakeTerminals()

    address = start_seat(terminals, "agent-one", "/work/seat", "/scripts/launch.sh", team, "zone-one", tab)

    assert address == "t1"
    terminal = terminals.get(address)
    assert terminal.name == "agent-one"
    assert terminal.cwd == "/work/seat"
    assert terminal.argv == ("bash", "/scripts/launch.sh")
    assert terminal.labels == {
        "dan.team": team,
        "dan.zone": "zone-one",
        "dan.seat": "agent-one",
        "herdr.space": team,
        "herdr.tab": label,
    }
    assert terminal.labels["herdr.tab"].partition(".")[2] == bare == tab
