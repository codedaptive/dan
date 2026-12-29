# codechi:test zit
from dataclasses import replace
from functools import partial
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.policy.permission_wait import PERMISSION_NO_S
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in


PANES = Path(__file__).parent / "fixtures" / "codex" / "panes"
ROLLOUT = "rollout-2026-12-23T14-56-08-01a2a4b0-a168-7641-93fe-78e8b4a3e35d.jsonl"
THREAD = "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"
ERROR_ROLLOUT = "rollout-2026-12-23T15-11-00-01a2a4be-3bbf-7680-92a8-edc94e06fcaa.jsonl"
ERROR_THREAD = "01a2a4be-3bbf-7680-92a8-edc94e06fcaa"


@pytest.mark.parametrize("pane,hold", [
    pytest.param("typed-enter-swallowed.txt", "typing", id="typed"),
    pytest.param("hook-trust-prompt.txt", "trust prompt", id="trust"),
    pytest.param("folder-trust-prompt.txt", "trust prompt", id="folder-trust"),
])
def test_screen_hold_codex(scenario, pane, hold):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (PANES / pane).read_text()
    session = team.session("a")
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Check this record")
    assert rt.screen_hold(session, team.state) == hold
    if hold == "trust prompt":
        assert rt.screen_hold(session, team.state) == hold
        path = fault_log_path(rt.ports.child_env()["HOME"])
        assert rt.files.exists(path)
        lines = rt.files.read_text(path).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-trust-prompt", "codeteam2", str(session.cwd))
        herdr.screen = (PANES / "idle-after-turn.txt").read_text()
        assert rt.screen_hold(session, team.state) is None
        herdr.screen = (PANES / pane).read_text()
        assert rt.screen_hold(session, team.state) == hold
        lines = rt.files.read_text(path).splitlines()
        assert len(lines) == 2
        assert [parse_fault_line(line).reason for line in lines] == ["codex-trust-prompt"] * 2
        herdr.screen = None
        rt.screen_hold(session, team.state)
        herdr.screen = (PANES / pane).read_text()
        assert rt.screen_hold(session, team.state) == hold
        assert len(rt.files.read_text(path).splitlines()) == 3
    assert herdr.keys == []
    assert herdr.prompts == []
    assert herdr.typed == []
    assert store.get(mid)["state"] != "delivered"
    assert not rt.ports.proc.processes


@pytest.mark.parametrize("pane", [
    pytest.param("typed-enter-swallowed.txt", id="typed"),
    pytest.param("permission-prompt.txt", id="permission"),
    pytest.param("hook-trust-prompt.txt", id="trust"),
    pytest.param("folder-trust-prompt.txt", id="folder-trust"),
])
def test_deliver_codex_held(scenario, pane):
    team, herdr, store, rt = scenario
    rt.ports.proc.programs["/opt/codex/bin/codex"] = lambda request: (0, Result(0))
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (PANES / pane).read_text()
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] != "delivered"
    assert not rt.ports.proc.processes
    assert herdr.keys == []
    assert herdr.prompts == []
    assert herdr.typed == []


@pytest.mark.parametrize("lines,pane,queued,launched", [
    pytest.param(range(1, 212), "idle-after-turn.txt", True, False, id="over-point"),
    pytest.param(range(1, 212), "idle-after-turn.txt", True, True, id="codex-home-from-launch"),
    pytest.param(range(1, 213), "idle-after-turn.txt", False, False, id="compacted-record"),
    pytest.param([*range(1, 212), 217], "idle-after-turn.txt", False, False, id="compaction-item"),
    pytest.param(range(1, 212), "compacting-manual.txt", False, False, id="compacting-pane"),
])
def test_refresh_at_point_codex(scenario, tmp_path, rollout_stand_in, lines, pane, queued, launched):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    home = {} if launched else {"CODEX_HOME": str(tmp_path / "codex")}
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home"), **home))
    team.idle_mode = "compact"
    team.state["a"]["sid"] = THREAD
    rollout_stand_in(tmp_path / "codex", ROLLOUT, lines)
    launch = f"export CODEX_HOME={tmp_path / 'codex'}\n" if launched else ""
    loop.write(team.dir / "launch/a.sh", launch + "export CT_CTX_PREPARE=0.5\nexport CODETEAM_CTX_WINDOW=20000\n")
    herdr.screen = (PANES / pane).read_text()
    result = rt.refresh_at_point({"a": "idle"}, team.state, loop.clock.now(), set(), {"a": team.session("a")})
    compact = [row for row in store.pending("a") if row["kind"] == "RUNTIME" and row["body"].startswith("/compact")]
    assert bool(compact) is queued
    assert result == (["a"] if queued else [])


@pytest.mark.parametrize("pane,line", [
    pytest.param("retry-reconnecting.txt", "Reconnecting... waiting for network (9s • esc to interrupt)", id="reconnecting"),
])
def test_api_retry_codex(scenario, tmp_path, rollout_stand_in, pane, line):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home"), CODEX_HOME=str(tmp_path / "codex")))
    team.state["a"]["sid"] = THREAD
    rollout_stand_in(tmp_path / "codex", ROLLOUT)
    herdr.screen = (PANES / pane).read_text()
    rt.api_retry(team.session("a"), team.state, "working")
    assert (team.state["a"].get("api_retry") or {}).get("line") == line
    assert (team.state["a"].get("api_retry") or {}).get("family") == "gpt-astra"
    assert team.state["a"].get("api_error") == line


@pytest.mark.parametrize("pane,rollout,thread,line,family", [
    pytest.param("retry-reconnecting.txt", ROLLOUT, THREAD, None, None, id="reconnecting-not-stall"),
    pytest.param("error-unknown-model.txt", ERROR_ROLLOUT, ERROR_THREAD,
                 "unknown provider for model no-such-model-toy", "no-such-model-toy", id="unknown-model-stall"),
    pytest.param("error-unknown-model.txt", ROLLOUT, THREAD, None, None, id="completed-turn-not-stall"),
])
def test_check_api_error_codex(scenario, tmp_path, rollout_stand_in, pane, rollout, thread, line, family):
    team, herdr, _, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home"), CODEX_HOME=str(tmp_path / "codex")))
    team.state["a"]["sid"] = thread
    rollout_stand_in(tmp_path / "codex", rollout)
    herdr.screen = (PANES / pane).read_text()
    if pane == "retry-reconnecting.txt":
        rt.api_retry(team.session("a"), team.state, "working")
    rt.check_api_error("a", team.state["a"])
    stall = team.state["a"].get("api_stall")
    if pane == "retry-reconnecting.txt":
        assert (team.state["a"].get("api_retry") or {}).get("line") == (
            "Reconnecting... waiting for network (9s • esc to interrupt)"
        )
    if line is None:
        assert stall is None
    else:
        assert (stall or {}).get("line") == line
        assert (stall or {}).get("family") == family


@pytest.mark.parametrize("pane", [pytest.param("permission-prompt.txt", id="unconfirmed-no")])
def test_screen_hold_codex_permission_no(scenario, pane):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (PANES / pane).read_text()
    session = team.session("a")
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Check this record")
    assert rt.screen_hold(session, team.state) == "permission prompt"
    rt.deliver(session, mid, team.state)
    assert store.get(mid)["state"] != "delivered"
    loop.clock.sleep(PERMISSION_NO_S)
    assert rt.screen_hold(session, team.state) == "permission prompt"
    assert herdr.keys == [("a", "3")]
    assert team.state["a"].get("prompt_pending") is True
    assert not any("answered No" in row["body"] for row in store.pending(held=True))
    assert not rt.ports.proc.processes
