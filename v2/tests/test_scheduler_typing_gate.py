"""A completed turn takes a delivered batch even when herdr stays working."""
import pytest

from conftest import integration_module
from codeteam2 import scheduler

pytestmark = integration_module


@pytest.mark.parametrize("phase", ["working", "idle"])
def test_tick_completion_takes_delivered_batch(exit_dialog_setup, monkeypatch, phase):
    setup = exit_dialog_setup
    clock = [1000.0]
    monkeypatch.setattr(scheduler, "ts", lambda: clock[0])
    setup.herdr.status["extract"] = "working"
    setup.herdr.completions = {"extract": 2}
    mid = setup.store.add("general", "Orc", "NOTE", "Coord-extract", "extract", "hello")
    setup.store.mark(mid, "delivered")
    setup.team.save_state({"extract": {"status": "working", "awaiting_turn": True, "delivered_at": 990.0,
                                      "delivered_seq": 1, "last_mids": [mid], "completion_seq": 1,
                                      "completion_term": "t-extract"}})
    setup.rt.tick()
    if phase == "working":
        assert setup.team.load_state()["extract"]["awaiting_turn"] is False
    else:
        setup.herdr.status["extract"] = "idle"
        clock[0] = 1100.0
        setup.rt.tick()
        assert setup.store.get(mid)["state"] == "delivered"
        assert setup.herdr.prompts == []
