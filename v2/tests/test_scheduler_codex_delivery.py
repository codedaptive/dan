# codechi:test zit
from dataclasses import replace
from functools import partial
from pathlib import Path
from shlex import quote
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.fakes.panes import FakePanes
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import install_record_stand_in, seat_harness_stand_in, thread_record_stand_in, with_typing
from loop_support import SCREEN_EMPTY, make_runtime


FIXTURES = Path(__file__).parent / "fixtures" / "codex"
CODEX = "/opt/codex/bin/codex"

@pytest.mark.parametrize("set_harness", [
    pytest.param(True, id="explicit-claude"),
    pytest.param(False, id="default-claude"),
])
def test_deliver_claude(scenario, set_harness):
    team, herdr, store, rt = scenario
    if set_harness:
        rt.seat_harness = seat_harness_stand_in({"a": "claude_code"})
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert herdr.prompts == [("a", team.state["a"]["sent_text"])]
    assert not rt.ports.proc.processes
    assert store.get(mid)["state"] == "delivered"

@pytest.mark.parametrize("screen,status,sid,record,expected", [
    pytest.param("idle-after-turn.txt", "idle", "T", "T", "T", id="idle"),
    pytest.param("working.txt", "working", "T", "T", "T", id="working"),
    pytest.param("idle-after-turn.txt", "idle", None, "R", "R", id="thread-from-hook-record"),
    pytest.param("idle-after-turn.txt", "idle", "T", "R", "R", id="hook-record-over-sid"),
])
def test_deliver_codex_queue(scenario, tmp_path, screen, status, sid, record, expected):
    team, herdr, store, rt = scenario
    if sid is None:
        team.state["a"].pop("sid")
    if record:
        swt = tmp_path / "seat" / "worktree"
        rt.files.ensure_folder(team.dir / "launch")
        rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(record))
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "panes" / screen).read_text()
    herdr.status["a"] = status
    team.state["a"]["status"] = status
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(0, (FIXTURES / "queue" / "idle-thread.txt").read_bytes())

    rt.ports.proc.programs[CODEX] = program
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert calls == [[CODEX, "queue", "--thread", expected, "--message", team.state["a"]["sent_text"]]]
    assert team.state["a"]["sid"] == expected
    assert herdr.prompts == []
    assert herdr.typed == []
    assert herdr.keys == []
    assert store.get(mid)["state"] == "delivered"
    assert not rt.files.exists(fault_log_path(rt.ports.child_env()["HOME"]))

@pytest.mark.parametrize("sid", [None, "synthetic-launch-id"], ids=["missing-sid", "synthetic-sid"])
def test_deliver_codex_types_first_mail_then_queues(scenario, tmp_path, sid):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    if sid is None:
        team.state["a"].pop("sid")
    else:
        team.state["a"]["sid"] = sid
    swt = tmp_path / "seat" / "worktree"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(0)

    rt.ports.proc.programs[CODEX] = program
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check the first record")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check the second record")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["delivered", "queued"]
    first_text = team.state["a"]["sent_text"]
    assert "Please check the first record" in first_text
    assert "Please check the second record" not in first_text
    assert herdr.prompts == [] and herdr.typed == [("a", first_text)] and herdr.keys == [("a", "enter")]
    assert herdr.key_times[0] - herdr.typing_times[0] >= 1
    assert team.state["a"]["last_mids"] == [first]
    assert calls == []
    assert not rt.files.exists(fault_log_path(rt.ports.child_env()["HOME"]))

    team.state["a"]["awaiting_turn"] = False
    rt.deliver(team.session("a"), second, team.state)
    assert store.get(second)["state"] == "queued"
    assert herdr.typed == [("a", first_text)] and herdr.keys == [("a", "enter")]
    assert calls == []

    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("hook-thread"))
    rt.deliver(team.session("a"), second, team.state)
    second_text = team.state["a"]["sent_text"]
    assert "Please check the second record" in second_text
    assert "Please check the first record" not in second_text
    assert calls == [[CODEX, "queue", "--thread", "hook-thread", "--message", second_text]]
    assert [store.get(mid)["state"] for mid in (first, second)] == ["delivered", "delivered"]
    assert store.get(first)["attempts"] == 1
    assert herdr.prompts == [] and herdr.typed == [("a", first_text)] and herdr.keys == [("a", "enter")]


@pytest.mark.parametrize("failure", [
    pytest.param("queue", id="queue-fails"),
    pytest.param("missing-bin", id="missing-bin"),
    pytest.param("unreadable", id="unreadable-record"),
])
def test_deliver_codex_fallback(scenario, tmp_path, failure):
    team, herdr, store, rt = scenario
    swt = tmp_path / "seat" / "worktree"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("T"))
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    if failure == "missing-bin":
        team.settings.install_record = install_record_stand_in()
    elif failure == "unreadable":
        team.settings.install_record = OSError("unreadable")
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(1, stderr=(FIXTURES / "queue" / "bad-thread-uuid.txt").read_bytes())

    rt.ports.proc.programs[CODEX] = program
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert len(calls) == (1 if failure == "queue" else 0)
    assert herdr.prompts == []
    assert herdr.typed == [("a", team.state["a"]["sent_text"])]
    assert herdr.keys == [("a", "enter")]
    assert herdr.key_times[0] - herdr.typing_times[0] >= 1
    assert store.get(mid)["state"] == "delivered"
    path = fault_log_path(rt.ports.child_env()["HOME"])
    lines = rt.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.reason, fault.tool, fault.folder) == ("codex-queue-failed", "codeteam2", str(team.session("a").cwd))

def test_deliver_codex_fallback_blocked(scenario, tmp_path):
    team, _, store, rt = scenario
    swt = tmp_path / "seat" / "worktree"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("T"))
    panes = with_typing(FakePanes(loop.clock), loop.clock)
    workspace = panes.workspace_create(str(team.dir), "test")["workspace"]["workspace_id"]
    pane = panes.panes(workspace)[0]["pane_id"]
    panes.attach_agent(pane, "a", status="blocked", screen=SCREEN_EMPTY, pid=4100, birth=1000.0)
    team.state["a"]["identity"] = panes.agent_identity("a")
    rt = make_runtime(team, log=Mock(), herdr=panes, store=store)
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(team.dir / "home")))
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    team.settings.install_record = install_record_stand_in()
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Please check this record")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "held"
    assert panes.prompts == []
    assert panes.typed == []
    assert panes.keys == []
    assert not rt.ports.proc.processes
    path = fault_log_path(rt.ports.child_env()["HOME"])
    lines = rt.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.reason, fault.tool, fault.folder) == ("codex-queue-failed", "codeteam2", str(team.session("a").cwd))
