# codechi:test zut
from dan.fakes.terminals import FakeTerminals
from dan.seat.stop_seat import stop_seat


def test_stop_seat():
    received = []

    def on_input(address, text):
        received.append((address, text))

    terminals = FakeTerminals(on_input=on_input)
    address = terminals.run(
        name="agent-one", cwd="/work/seat", argv=["bash", "/scripts/launch.sh"],
        labels={"dan.team": "team-one", "dan.seat": "agent-one"},
    ).address

    assert stop_seat(terminals, address) is None
    assert received == [(address, "/exit\r")]
    assert terminals.get(address).state == "live"
