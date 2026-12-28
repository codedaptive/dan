# codechi:test rit
"""Mail reaches a seat at its recorded address."""

import pytest
from dan.scheduler.record_end import record_end
from dan.testing.scheduler_put_seat import put_seat

from loop_support import starts_turns


@pytest.mark.parametrize("ended, state", [
    pytest.param(False, "delivered", id="live-address"),
    pytest.param(True, "held", id="ended-run"),
])
def test_deliver_to_recorded_address(exit_dialog_setup, ended, state):
    setup = exit_dialog_setup
    address = put_seat(setup.rt, setup.session, "extract")
    assert setup.rt.terminals.get(address).labels["herdr.tab"] == "fake.extract"
    inputs = starts_turns(setup.rt.terminals)
    st = setup.team.load_state()
    st["extract"].update(starting_at=1000.0)
    if ended:
        setup.rt.terminals.exit(address, 0)
        record_end(st["extract"], 1001.0, 0)
    setup.team.save_state(st)
    mid = setup.store.add("general", "Orc", "REQUEST", "Coord-extract", "extract", "check this message")
    setup.rt.deliver(setup.session, [mid], st)
    assert setup.store.get(mid)["state"] == state
    assert [(to, "check this message" in text) for to, text in inputs] == ([] if ended else [(address, True)])
    assert setup.herdr.prompts == []
    if ended:
        assert setup.store.get(mid)["note"] == "not_found"
        assert setup.rt.tick()[1] == {"extract": "absent"}

