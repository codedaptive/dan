# codechi:test rit
"""Plan exit confirmation and discard stale stop state at start."""
import pytest
from dan.scheduler.plan import plan

from loop_support import DiskTeam, make_runtime

NOW = 1_000_000.0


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


@pytest.mark.parametrize("field", ["stopping_at", "stop_reason"])
def test_start_clears_previous_stop_state(tmp_path, field):
    team = DiskTeam(tmp_path, ["a"])
    seat = team.session("a")
    seat.kind = "staff"
    st = {"a": {"stopping_at": NOW - 120, "stop_reason": "sleep"}}
    team.save_state(st)
    rt = make_runtime(team, log=lambda _: None)
    assert rt.start(seat, st)
    assert st["a"].get(field) is None
    assert team.load_state()["a"].get(field) is None
