# codechi:test zit
import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop


@pytest.mark.parametrize("harness,has_source,expect_fault", [
    pytest.param("codex", False, True, id="codex_no_claude_source"),
    pytest.param("codex", True, False, id="codex_with_claude_source"),
    pytest.param("claude_code", False, False, id="claude_seat_no_claude_source"),
])
def test_tick_agents_unchecked_fault(scenario, harness, has_source, expect_fault):
    team, herdr, store, rt = scenario
    team.t.m["lanes"] = [{"name": "a", "harness": harness}]
    if has_source:
        team.t.m["claude_source"] = "/claude"
    team.state["a"].update(starting_at=loop.clock.now(), first_turn_seen=True)
    path = fault_log_path(rt.ports.child_env()["HOME"])
    for _ in range(2):
        rt.tick()
        assert team.state["a"]["agents_checked"] == team.state["a"]["starting_at"]
        assert rt.files.exists(path) is expect_fault
        if expect_fault:
            lines = rt.files.read_text(path).splitlines()
            assert len(lines) == 1
            fault = parse_fault_line(lines[0])
            assert fault is not None
            assert (fault.reason, fault.tool, fault.folder) == (
                "codex-agents-unchecked", "codeteam2", str(team.session("a").cwd)
            )
