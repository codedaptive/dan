# codechi:test zit
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.scheduler.constants import STOP_GRACE_S
from dan.testing.scheduler_codex import seat_harness_stand_in


PANES = Path(__file__).parent / "fixtures" / "codex" / "panes"


@pytest.mark.parametrize("reason,age", [
    pytest.param("asked", STOP_GRACE_S + 1, id="asked-old-trust"),
    pytest.param("sleep", 1, id="sleep-recent-trust"),
])
def test_confirm_exit_codex(scenario, reason, age):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    session = team.session("a")
    now = rt.clock.now()
    stopping_at = now - age
    team.state["a"].update(stop_reason=reason, stopping_at=stopping_at, exit_confirmed=False,
                           state_since=now - 120)
    herdr.screen = (PANES / "hook-trust-prompt.txt").read_text()
    rt.confirm_exit(session, team.state)
    rt.confirm_exit(session, team.state)
    assert herdr.keys == []
    assert team.state["a"]["stopping_at"] == stopping_at
    assert team.state["a"]["exit_confirmed"] is False
    path = fault_log_path(rt.ports.child_env()["HOME"])
    assert rt.files.exists(path)
    lines = rt.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert fault.reason == "codex-trust-prompt"
