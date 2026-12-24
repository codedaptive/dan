# codechi:test zit
import json
from types import SimpleNamespace

import pytest

from dan.model.process import Result


@pytest.mark.parametrize("refused", [True, False], ids=["refused-and-allowed", "all-allowed"])
def test_cmd_launch_continues_after_refusal(runtime_session, render_team, shared_files, tmp_path, capsys, refused):
    session = runtime_session
    team = render_team({})
    team.home = team.root = tmp_path
    team.team_file = tmp_path / "team.json"
    team.sessions_file = tmp_path / "sessions.json"
    team.assistants = {
        "first": {"model": "gemini-helium-high" if refused else "claude-opus-5-5"},
        "second": {"model": "claude-opus-5-5"},
    }
    team.staff = lambda: ["first", "second"]
    team.managed = lambda name: True
    team.assistant_cwd = lambda name: tmp_path / name
    team.profile_of = lambda name: None
    team.expand = lambda value: value
    team.effort_of = lambda name: None
    team.compact_window_of = lambda name: None
    team.isolate, team.env, team.model, team.lane_permission_mode = False, {}, "claude-opus-5-5", ""
    session.WINDOWS_FILE = tmp_path / "windows.toml"
    shared_files.ensure_folder(session.ROLES_DIR)
    shared_files.write_text(session.ROLES_DIR / "orchestrator.md", "role")
    shared_files.write_text(session.ROLES_DIR / "assistant.md", "role")
    shared_files.ensure_folder(tmp_path / "launch")
    shared_files.write_text(team.team_file, json.dumps({"lanes": {}}))
    shared_files.write_text(team.sessions_file, json.dumps({"first": {"id": "first-old"}, "second": {"id": "second-old"}}))
    projects = tmp_path / ".claude" / "projects" / "project"
    shared_files.ensure_folder(projects)
    for sid in ("first-old", "second-old"):
        shared_files.write_text(projects / f"{sid}.jsonl", "")
    session.ports.proc.programs["pgrep"] = lambda call: (0, Result(1, b""))
    session.ports.proc.programs["open"] = lambda call: (0, Result(0, b""))
    session.ports.touch = lambda path: shared_files.write_text(path, "")
    args = SimpleNamespace(targets=["first", "second"], here=False, dry_run=False, resume=False)
    exit_code = None
    try:
        session.cmd_launch(team, args)
    except SystemExit as error:
        exit_code = error.code
    state = json.loads(shared_files.read_text(team.sessions_file))
    if refused:
        assert state["first"]["id"] == "first-old"
        assert state["first"].get("previous", []) == []
        assert not shared_files.exists(tmp_path / "launch" / "first.started")
        assert exit_code is not None and exit_code != 0
        output = capsys.readouterr()
        assert "gemini-helium-high" in output.out + output.err
    else:
        assert exit_code is None
        assert state["first"]["id"] != "first-old"
        assert state["first"]["previous"] == ["first-old"]
        assert shared_files.exists(tmp_path / "launch" / "first.started")
    assert state["second"]["id"] != "second-old"
    assert state["second"]["previous"] == ["second-old"]
    assert shared_files.exists(tmp_path / "launch" / "second.started")
