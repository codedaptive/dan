# codechi:test rit
"""Plan exit confirmation and discard stale stop state at start."""
import copy
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.manifest.seat_harness import seat_harness
from dan.scheduler.runtime import Runtime
from dan.testing import scheduler as loop

from loop_support import loop_screen

from dan.scheduler.plan import plan  # noqa: E402

NOW = 1_000_000.0
SESSION = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")


def actions(record):
    return plan(sessions=[("a", "lane")], status={"a": "blocked"}, pending={},
                st={"a": record}, now=NOW, cap=16, swap_idle_min=20,
                blocked_alert_min=2, gather_s=0)


@pytest.mark.parametrize("record, expected", [
    ({"stopping_at": NOW - 120, "exit_confirmed": False}, True),
    ({"status": "blocked", "state_since": NOW - 120, "stopping_at": None,
      "exit_confirmed": True, "stop_reason": "sleep"}, True),
    ({"status": "blocked", "state_since": NOW - 120, "stopping_at": None,
      "exit_confirmed": True, "stop_reason": "sleep", "dialog_checked": NOW - 120}, False),
])
def test_plan_blocked_exit_dialog(record, expected):
    assert (("confirm_exit", "a") in actions(record)) is expected


class FakeTeam:
    def __init__(self, state):
        self.state = copy.deepcopy(state)
        self.data = SimpleNamespace(manifest={})
        self.home = loop.root / "home"
        self.dir = self.home / "v2"

    def state_lock(self):
        return nullcontext()

    def _read_state(self):
        return copy.deepcopy(self.state)

    def _write_state(self, state):
        self.state = copy.deepcopy(state)

    def write_launch_script(self, session, resume_sid, mail):
        return "fake-script", "new-sid"


@pytest.mark.parametrize("field", ["stopping_at", "stop_reason"])
def test_start_clears_previous_stop_state(field):
    st = {"a": {"stopping_at": NOW - 120, "stop_reason": "sleep"}}
    team = FakeTeam(st)
    rt = SimpleNamespace(
        team=team,
        seat_harness=seat_harness,
        store=SimpleNamespace(pending=lambda key: []),
        herdr=SimpleNamespace(pane_run=lambda pane, command: None),
        ensure_lane_rendered=lambda session: None,
        workspace=lambda: "workspace",
        ensure_pane=lambda session, workspace: "pane",
        panes_by_label=lambda workspace: {"agent-a": {"pane_id": "pane"}},
        log=lambda line: None,
    )
    rt.clock = loop.clock
    rt.ports = loop_screen()
    rt.files = loop.files
    with patch.object(loop.clock, "now", return_value=NOW):
        assert Runtime.start(rt, SESSION, st)
    assert st["a"].get(field) is None
    assert team.state["a"].get(field) is None
