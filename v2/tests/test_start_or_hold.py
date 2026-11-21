"""start_or_hold (work order start-agent-check): a planned start is made, resuming per start_resumes, unless another
session's start holds it. Unit tests: a fake runtime records starts and logs."""
import sys
import pytest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_or_hold import start_or_hold  # noqa: E402

NOW = 1_000_000.0


class FakeRuntime:
    def __init__(self, cfg=None, result=True):
        self.team = SimpleNamespace(cfg=cfg or {})
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.result = result

    def start(self, s, st, resume=False):
        self.starts.append((s.key, resume))
        return self.result


def session(key):
    return SimpleNamespace(key=key, display=f"Coord-{key}")


@pytest.mark.parametrize("cfg, result, st, expected_result, starts, logs", [
    pytest.param({}, True, {"b": {"sid": "s-old"}}, True, [("b", False)], None, id="fresh"),
    pytest.param({}, True, {"b": {"sid": "s-old", "agents_resume": True}}, None, [("b", True)], None,
                 id="agents-resume"),
    pytest.param({"resume": True}, True, {"b": {"sid": "s-old"}}, None, [("b", True)], None, id="team-resume"),
    pytest.param({}, False, {}, False, [("b", False)], None, id="refused"),
    pytest.param({}, True, {"a": {"starting_at": NOW - 12, "first_turn_seen": False}}, False, [],
                 ["start Coord-b held: a started 12s ago and has not shown its first turn"], id="held"),
    pytest.param({}, True, {"a": {"starting_at": NOW + 3}}, False, None,
                 ["start Coord-b held: a started 0s ago and has not shown its first turn"], id="same-tick"),
])
def test_start_or_hold(cfg, result, st, expected_result, starts, logs):
    rt = FakeRuntime(cfg=cfg, result=result)
    actual = start_or_hold(rt, session("b"), st, NOW)
    if expected_result is not None:
        assert actual is expected_result
    if starts is not None:
        assert rt.starts == starts
    if logs is not None:
        assert rt.logs == logs
