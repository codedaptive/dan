# codechi:test zit
import json

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_run import held_run
from dan.model.process import Result


@pytest.mark.parametrize("exits,record_exit,repeat", [
    pytest.param([3], 3, False, id="exit-3"),
    pytest.param([-15], 143, False, id="sigterm"),
    pytest.param([5, 5], 5, True, id="repeat-work-remains"),
])
def test_held_run(ports, tmp_path, exits, record_exit, repeat):
    record = tmp_path / "held.json"
    calls = []

    def run(call):
        calls.append(call.argv)
        return 1, Result(exits[len(calls) - 1] if len(calls) <= len(exits) else 99)

    ports.proc.programs["ccjin"] = run
    options = {"repeat": True} if repeat else {}
    assert held_run(ports, ForwardSignals(ports), "T", str(record), "ccjin", ["prove"], **options) == exits[-1]
    assert calls == [("ccjin", "prove")] * len(exits)
    assert json.loads(ports.files.read_text(record)) == {
        "ticket": "T", "inherited": True, "submitted": None,
        "started": 1_800_000_000, "finished": 1_800_000_000 + len(exits),
        "waited_s": 0, "ran_s": len(exits), "exit": record_exit,
    }
