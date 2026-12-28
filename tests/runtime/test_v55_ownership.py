# codechi:test zit
"""Identity, pane targeting and the watch-agent absence grace period."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.runtime.seats import GRACE_S, SIDECAR


@pytest.mark.parametrize(("case", "expected"), [
    ("owned", "%8"),
    ("reused", None),
    ("gone", None),
    ("different-group", None),
    ("same-group", "%8"),
    ("failed", None),
    ("orc", None),
    ("designer", None),
    ("pid-gone", None),
    ("pgid-error", None),
])
def test_owned_pane(runtime_session, monkeypatch, case, expected):
    session = runtime_session
    team = SimpleNamespace(assistants={"designer": {"role": "designer"}})
    name = case if case in ("orc", "designer") else "lane"
    proc = session.ports.proc
    proc.programs["owner"] = lambda call: (3600, Result(0))
    pid = proc.spawn_detached(["owner"])
    other_pid = proc.spawn_detached(["owner"])
    proc.processes[pid].group = 17
    proc.processes[other_pid].group = 17 if case == "same-group" else 18
    if case == "pid-gone":
        proc.processes[pid].ends = session.ports.clock.monotonic()
    pane_pid = other_pid if case in ("different-group", "same-group", "pid-gone", "pgid-error") else pid
    session.live_tabs = lambda: {} if case == "gone" else {"tab": "@7"}
    session.tab_of = lambda *args: "tab"
    session._RT = SimpleNamespace(owner_matches=lambda e: case != "reused")

    def display(call):
        assert call.argv[3:7] == ("display-message", "-p", "-t", "@7")
        return 0, Result(1 if case == "failed" else 0, f"%8 {pane_pid}".encode())

    proc.programs["tmux"] = display
    if case == "pgid-error":
        probe = Mock(side_effect=ProcessError("process group unavailable"))
        monkeypatch.setattr(proc, "pgid", probe)
        with pytest.raises(RuntimeError, match=str(pid)):
            session.owned_pane(team, {}, name, {"pid": pid})
        probe.assert_called_once_with(pid)
    elif case == "failed":
        with pytest.raises(RuntimeError, match="display-message"):
            session.owned_pane(team, {}, name, {"pid": pid})
    else:
        assert session.owned_pane(team, {}, name, {"pid": pid}) == expected


@pytest.mark.parametrize("case", ["owned", "unowned", "restarted", "probe", "legacy", "legacy-stop"])
def test_checked_typing_preserves_newer_launch(runtime_session, shared_files, tmp_path, case):
    session = runtime_session
    team = SimpleNamespace(home=tmp_path, assistants={})
    record = {"pid": 42, "launched_at": 2}
    if not case.startswith("legacy"):
        record["birth"] = "birth"
    with session.registry_txn(team) as registry:
        registry["lane"] = {**record, "launched_at": 3 if case == "restarted" else 2}
    session.owned_pane = Mock(return_value="%8" if case == "owned" else None,
                              side_effect=RuntimeError("offline") if case == "probe" else None)
    session.type_into = Mock(return_value=True)
    session.ports.proc.programs["tmux"] = lambda call: (0, Result(0))
    assert session.type_checked(team, {}, "lane", record, "text", stop=case == "legacy-stop") == (case in ("owned", "legacy"))
    assert session.type_into.called == (case == "legacy")
    sent = [p.invocation.argv[3:] for p in session.ports.proc.processes.values()]
    assert sent == ([("send-keys", "-t", "%8", "-l", "text"), ("send-keys", "-t", "%8", "Enter")] if case == "owned" else [])
    saved = json.loads(shared_files.read_text(tmp_path / "registry.json"))["lane"]
    assert ("unknown_owner" in saved) == (case in ("unowned", "legacy-stop"))
    assert ("owner_probe_failed" in saved) == (case == "probe")


@pytest.mark.parametrize("second", [None, "", "absent from herdr", "pane closed"])
def test_session_ended_needs_two_answered_absences(runtime_session, shared_files, tmp_path, second):
    session = runtime_session
    session.ports.pid = lambda: 77
    session.seat_of = lambda sid: {"team": tmp_path, "key": "cli", "herdr_session": "demo", "newer": None}
    session.herdr_of = Mock()
    session._absence = Mock(side_effect=["pane closed", "pane closed", second])
    assert session.session_ended("sid") is None
    shared_files.clock.sleep(GRACE_S - 1)
    assert session.session_ended("sid") is None
    shared_files.clock.sleep(1)
    result = session.session_ended("sid")
    assert bool(result) == bool(second)
    firsts = json.loads(shared_files.read_text(tmp_path / SIDECAR))
    assert ("sid" in firsts) == (second != "")


@pytest.mark.parametrize("manifest, symlink", [
    pytest.param('product="t"', False, id="string"),
    pytest.param('product=5', False, id="non-string"),
    pytest.param('product=""', False, id="blank"),
    pytest.param('', False, id="absent"),
    pytest.param('', True, id="symlink"),
])
def test_restarted_seat_skips_pane_probe(runtime_session, shared_files, tmp_path, manifest, symlink):
    runtime_session.ports.env["CODETEAM_HOME"] = str(tmp_path)
    runtime_session.ports.agent_name = Mock(side_effect=lambda product, key: f"{product}-{key}")
    shared_files.ensure_folder(tmp_path / "teams")
    if symlink:
        shared_files.ensure_folder(tmp_path / "real")
        shared_files.write_text(tmp_path / "real/t.toml", manifest)
        shared_files.symlink(tmp_path / "teams/link.toml", tmp_path / "real/t.toml")
    else:
        shared_files.write_text(tmp_path / "teams/t.toml", manifest)
    state = tmp_path / "devlop/team-t/team/v2/state.json"
    shared_files.ensure_folder(state.parent)
    shared_files.write_text(state, json.dumps({"cli": {"sid": "new", "earlier_sids": [{"sid": "old", "ended_at": 0}]}}))
    assert runtime_session.session_ended("old") == "session ended: seat cli started since under session new (at 1970-01-01T00:00:00+00:00)"
    runtime_session.ports.agent_name.assert_called_once_with("t", "cli")
    assert not shared_files.exists(state.parent.parent / SIDECAR)


@pytest.mark.parametrize("has_child", [pytest.param(True, id="claude-child"), pytest.param(False, id="no-claude-child")])
def test_launched_claude(runtime_session, team, has_child):
    from dan.runtime.supervisor import Supervisor

    ports = runtime_session.ports
    runtime_session._RT = Supervisor(ports)
    proc = ports.proc
    proc.programs["worker"] = lambda call: (60, Result(0))
    parent = proc.spawn_detached(["worker", str(team.home / "launch" / "cli.sh")])
    other = proc.spawn_detached(["worker", "unrelated"])
    child = proc.spawn_detached(["worker", "claude"])
    proc.processes[child].parent = parent if has_child else other
    assert runtime_session.launched_claude(team, "cli") == (child if has_child else None)


@pytest.mark.parametrize("name", [pytest.param("cli", id="claude-child")])
def test_cmd_procreg(runtime_session, team, shared_files, name):
    from dan.runtime.supervisor import Supervisor

    ports = runtime_session.ports
    runtime_session._RT = Supervisor(ports)
    proc = ports.proc
    proc.programs["worker"] = lambda call: (60, Result(0))
    parent = proc.spawn_detached(["worker", "launch"])
    other = proc.spawn_detached(["worker", "helper"])
    child = proc.spawn_detached(["worker", "claude"])
    proc.processes[other].parent = parent
    proc.processes[child].parent = parent
    team.sessions_file = team.home / "sessions.json"
    team.assistants = {name: {}}
    team.assistant_cwd = lambda name: team.root
    team.lane_permission_mode = ""
    team.model = "model"
    shared_files.write_text(team.team_file, '{"lanes": {}}')
    shared_files.write_text(team.sessions_file, '{"cli": {"id": "session-id"}}')
    runtime_session.cmd_procreg(team, SimpleNamespace(parent=parent, name=name))
    entry = json.loads(shared_files.read_text(team.home / "registry.json"))[name]
    assert entry["state"] == "awake"
    assert entry["pid"] == child
    assert entry["birth"] == "0.000000"
    assert entry["cwd"] == str(team.root)
    assert entry["sid"] == "session-id"


@pytest.mark.parametrize("case", ["live", "gone", "probe"])
def test_launching_records_pid_and_birth_together(runtime_session, team, shared_files, case):
    session = runtime_session
    team.sessions_file = team.home / "sessions.json"
    session.launched_claude = lambda *args: 42
    session.launch_target = lambda *args: (team.root,)
    session._RT = SimpleNamespace(proc_start=Mock(return_value="birth" if case == "live" else None,
                                                 side_effect=RuntimeError("ps") if case == "probe" else None))
    with session.registry_txn(team) as registry:
        registry["cli"] = {"state": "launching", "launching_since": 0}
    shared_files.clock.sleep(session.LAUNCH_GRACE_MIN * 60 + 1)
    session.settle_launching(team, {})
    entry = json.loads(shared_files.read_text(team.home / "registry.json"))["cli"]
    assert entry["state"] == {"live": "awake", "gone": "asleep", "probe": "launching"}[case]
    assert (entry.get("pid"), entry.get("birth")) == ((42, "birth") if case == "live" else (None, None))


@pytest.mark.parametrize("case", ["blocked", "timeout", "compacted"])
def test_compact_recovers_only_after_a_new_boundary(runtime_session, team, shared_files, monkeypatch, case):
    from dan.runtime.api_resume.resume import cmd_compact_now
    from dan.runtime.typing_panes import TypingPanes

    shared_files.write_text(team.team_file, '{"lanes": {"cli": {}}}')
    transcript = team.home / "transcript"
    shared_files.write_text(transcript, '"compact_boundary"')
    typed = []

    def type_checked(session, t, lanes, name, entry, text, stop):
        typed.append(text)
        if case == "compacted":
            shared_files.write_text(transcript, '"compact_boundary"\n"compact_boundary"')
        return case != "blocked"

    monkeypatch.setattr(TypingPanes, "type_checked", type_checked)
    cmd_compact_now(runtime_session, team, SimpleNamespace(session="cli", transcript=transcript))
    assert typed[0] == "/compact"
    assert len(typed) == (2 if case == "compacted" else 1)
    if case == "compacted":
        assert "codeteam watch cli --now" in typed[1]
