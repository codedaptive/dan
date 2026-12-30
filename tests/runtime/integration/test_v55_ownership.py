# codechi:test zit
"""Identity, pane targeting and the watch-agent absence grace period."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.runtime.seats import GRACE_S, SIDECAR


@pytest.mark.parametrize("case", ["owned", "reused", "gone", "different-group", "same-group", "failed", "orc", "designer"])
def test_owned_pane(runtime_session, case):
    session = runtime_session
    team = SimpleNamespace(assistants={"designer": {"role": "designer"}})
    name = case if case in ("orc", "designer") else "lane"
    session.live_tabs = lambda: {} if case == "gone" else {"tab": "@7"}
    session.tab_of = lambda *args: "tab"
    session._RT = SimpleNamespace(owner_matches=lambda e: case != "reused")
    def display(call):
        assert call.argv[3:7] == ("display-message", "-p", "-t", "@7")
        return 0, Result(1 if case == "failed" else 0, b"%8 44" if "group" in case else b"%8 42")
    session.ports.proc.programs["tmux"] = display
    session.ports.proc.programs["ps"] = lambda call: (0, Result(0, b"42" if case == "same-group" else call.argv[-1].encode()))
    if case == "failed":
        with pytest.raises(RuntimeError, match="display-message"):
            session.owned_pane(team, {}, name, {"pid": 42})
    else:
        assert session.owned_pane(team, {}, name, {"pid": 42}) == ("%8" if case in ("same-group", "owned") else None)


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


@pytest.mark.parametrize("v2, expected", [
    pytest.param("", "codeteam", id="default"),
    pytest.param('\n[v2]\nherdr_session = "lane-x"', "lane-x", id="configured"),
    pytest.param('\n[v2]\nsave_push = "yes"', None, id="invalid-settings"),
    pytest.param('\nv2 = "x"', None, id="not-a-table"),
])
def test_seat_of_herdr_session(runtime_session, shared_files, tmp_path, v2, expected):
    runtime_session.ports.env[env_name("CODETEAM_HOME")] = str(tmp_path)
    runtime_session.ports.agent_name = lambda product, key: f"{product}-{key}"
    shared_files.ensure_folder(tmp_path / "teams")
    shared_files.write_text(tmp_path / "teams/t.toml", 'product="t"' + v2)
    state = tmp_path / "devlop/t-team/team/v2/state.json"
    shared_files.ensure_folder(state.parent)
    shared_files.write_text(state, json.dumps({"cli": {"sid": "s1"}}))
    seat = runtime_session.seat_of("s1")
    if expected is None:
        assert seat is None
    else:
        assert seat["herdr_session"] == expected


def test_restarted_seat_skips_pane_probe(runtime_session, shared_files, tmp_path):
    runtime_session.ports.env[env_name("CODETEAM_HOME")] = str(tmp_path)
    runtime_session.ports.agent_name = lambda product, key: f"{product}-{key}"
    shared_files.ensure_folder(tmp_path / "teams")
    shared_files.write_text(tmp_path / "teams/t.toml", 'product="t"')
    state = tmp_path / "devlop/t-team/team/v2/state.json"
    shared_files.ensure_folder(state.parent)
    shared_files.write_text(state, json.dumps({"cli": {"sid": "new", "earlier_sids": [{"sid": "old", "ended_at": 0}]}}))
    assert runtime_session.session_ended("old") == "session ended: seat cli started since under session new (at 1970-01-01T00:00:00+00:00)"
    assert not shared_files.exists(state.parent.parent / SIDECAR)


@pytest.mark.parametrize("case", ["owned", "gone", "reused", "unknown", "probe", "command", "cwd"])
def test_precise_kill_requires_identity_command_and_folder(runtime_session, tmp_path, case):
    from dan.runtime.supervisor import Supervisor

    ports = runtime_session.ports
    ports.kill = ports.proc.signal
    ports.proc.programs["child"] = lambda req: (0 if case == "gone" else 60, Result(0))
    pid = ports.proc.spawn_detached(["child"])

    def ps(req):
        if req.argv[2] == "lstart=":
            assert req.env["TZ"] == "UTC0" and req.env["LC_ALL"] == "C"
            return 0, Result(2) if case == "probe" else Result(0, b"birth\n")
        return 0, Result(0, b"other" if case == "command" else b"claude")

    ports.proc.programs["ps"] = ps
    cwd = tmp_path / "elsewhere" if case == "cwd" else tmp_path
    ports.proc.programs["lsof"] = lambda req: (0, Result(0, f"n{cwd}\n".encode()))
    processes = Supervisor(ports)
    entry = {"pid": pid, "birth": {"reused": "old", "unknown": None}.get(case, "birth"), "cwd": str(tmp_path)}
    stopped = case in ("owned", "gone")
    assert processes.precise_kill("cli", entry) is stopped
    assert ports.proc.pid_alive(pid) is not stopped
    assert ("kill_refused" in entry) is not stopped
    if case == "probe":
        assert "owner probe failed" in entry["kill_refused"]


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
        prompt = typed[1]
        watch = prompt.index("codeteam watch cli --now")
        assert prompt.index("Cold-start recovery") < watch
        assert prompt.index("authorized previous local transcript") < prompt.index("same team and seat") < watch
        assert ".claude/commands/recover-from-compact.md" not in prompt
