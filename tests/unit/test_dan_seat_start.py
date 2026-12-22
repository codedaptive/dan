# codechi:test zut
from dan.fakes.terminals import FakeTerminals
from dan.seat.start_seat import start_seat


def test_start_seat():
    terminals = FakeTerminals()

    address = start_seat(terminals, "agent-one", "/work/seat", "/scripts/launch.sh", "team-one", "zone-one", "tab-one")

    assert address == "t1"
    terminal = terminals.get(address)
    assert terminal.name == "agent-one"
    assert terminal.cwd == "/work/seat"
    assert terminal.argv == ("bash", "/scripts/launch.sh")
    assert terminal.labels == {
        "dan.team": "team-one",
        "dan.zone": "zone-one",
        "dan.seat": "agent-one",
        "herdr.space": "team-one",
        "herdr.tab": "tab-one",
    }
