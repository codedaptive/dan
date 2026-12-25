# codechi:test rit
"""A completed turn takes a delivered batch even when the seat stays working."""
import pytest
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import starts_turns


@pytest.mark.parametrize("phase", ["working", "idle"])
def test_tick_completion_takes_delivered_batch(exit_dialog_setup, monkeypatch, phase):
    setup = exit_dialog_setup
    clock = [1000.0]
    monkeypatch.setattr(loop.clock, "now", lambda: clock[0])
    address = put_seat(setup.rt, setup.session, "extract")
    setup.rt.terminals.report(address, "working")
    setup.rt.tick()
    mid = setup.store.add("general", "Orc", "NOTE", "Coord-extract", "extract", "hello")
    setup.store.mark(mid, "delivered")
    setup.team.update_state("extract", {"awaiting_turn": True, "delivered_at": 990.0, "last_mids": [mid]})
    setup.rt.terminals.report(address, "idle")
    setup.rt.terminals.report(address, "working")
    setup.rt.tick()
    if phase == "working":
        assert setup.team.load_state()["extract"]["awaiting_turn"] is False
    else:
        setup.rt.terminals.report(address, "idle")
        sent = starts_turns(setup.rt.terminals)
        clock[0] = 1100.0
        setup.rt.tick()
        assert setup.store.get(mid)["state"] == "delivered"
        assert sent == []
