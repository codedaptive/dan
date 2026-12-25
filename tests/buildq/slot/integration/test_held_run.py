# codechi:test zit
import json

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_run import held_run
from dan.model.process import Result


@pytest.mark.parametrize("code,record_exit", [
    pytest.param(3, 3, id="exit-3"),
    pytest.param(-15, 143, id="sigterm"),
])
def test_held_run(ports, tmp_path, code, record_exit):
    record = tmp_path / "held.json"
    ports.proc.programs["ccjin"] = lambda call: (1, Result(code if call.argv == ("ccjin", "prove") else 99))
    assert held_run(ports, ForwardSignals(ports), "T", str(record), "ccjin", ["prove"]) == code
    assert json.loads(ports.files.read_text(record)) == {
        "ticket": "T", "inherited": True, "submitted": None,
        "started": 1_800_000_000, "finished": 1_800_000_001,
        "waited_s": 0, "ran_s": 1, "exit": record_exit,
    }
