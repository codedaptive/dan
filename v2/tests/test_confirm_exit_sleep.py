"""Exit confirmations for voluntary and forced sleep."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.scheduler import Runtime  # noqa: E402

NOW = 1_000_000.0
SESSION = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")


class FakeHerdr:
    def __init__(self):
        self.keys = []

    def agent_read(self, agent, lines):
        return "Background work is running\nExit and stop tasks"

    def agent_send_keys(self, agent, key):
        self.keys.append(key)


def confirm(reason):
    herdr, logs = FakeHerdr(), []
    rt = SimpleNamespace(herdr=herdr, log=logs.append)
    st = {"a": {"stop_reason": reason, "stopping_at": NOW - 1}}
    with patch("codeteam2.scheduler.ts", return_value=NOW):
        Runtime.confirm_exit(rt, SESSION, st)
    return herdr.keys, st["a"], logs


@pytest.mark.parametrize("reason, expected_keys, check_hold", [
    pytest.param("sleep", ["esc"], True, id="sleep"),
    pytest.param("agents", ["esc"], True, id="agents"),
    pytest.param("asked", ["enter"], False, id="asked"),
])
def test_confirm_exit(reason, expected_keys, check_hold):
    keys, rec, logs = confirm(reason)
    assert "Coord-a" in logs[0]
    assert keys == expected_keys
    if check_hold:
        assert rec["stopping_at"] is None
        assert rec["bg_until"] == NOW + 600
