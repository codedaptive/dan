# codechi:test zit
import io
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("kind", ["RULING", "ruling"])
@pytest.mark.parametrize("team_exists", [False, True], ids=["no-team", "team"])
def test_cmd_say_refuses_ruling(runtime_session, tmp_path, shared_files, kind, team_exists):
    runtime_session.ports.arguments = lambda: ["say"]
    runtime_session.ports.route_away = lambda *args: False
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json", manifest=tmp_path / "local-team.toml",
                           assistants={}, links=[])
    if team_exists:
        shared_files.write_text(team.team_file, '{"lanes": {}}')
    args = SimpleNamespace(type=kind, channel="invalid", sender="Orc-Example", to="Designer", text=["hello"])
    with pytest.raises(SystemExit) as exc:
        runtime_session.cmd_say(team, args)
    assert str(exc.value) == "type must be one of REQUEST, ANSWER, NOTE, STATUS, BUG, PUSHED, DONE, READY, REPORT"


@pytest.mark.parametrize("channel,kind,expected_error", [
    ("reports", "report", None),
    ("general", "REPORT", "REPORT is accepted only on the reports channel"),
], ids=["reports", "general"])
def test_cmd_say_report(runtime_session, tmp_path, shared_files, monkeypatch, channel, kind, expected_error):
    runtime_session.ports.arguments = lambda: ["say"]
    runtime_session.ports.route_away = lambda *args: False
    monkeypatch.setenv("CODETEAM_SESSION", "Director")
    runtime_session.ports.env = {**runtime_session.ports.env, "CODETEAM_SESSION": "Director"}
    output = io.StringIO()
    runtime_session.ports.stdout = lambda: output
    calls = []
    result = SimpleNamespace(returncode=0, stdout="saved /x/today.md\n", stderr="")

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return result

    runtime_session.ports.run = run
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json", manifest=tmp_path / "local-team.toml",
                           assistants={}, links=[])
    shared_files.write_text(team.team_file, '{"lanes": {}}')
    args = SimpleNamespace(type=kind, channel=channel, sender="Director", to="today.md", text=["report", "text"])
    try:
        runtime_session.cmd_say(team, args)
    except SystemExit as exc:
        error = str(exc)
    else:
        error = None
    assert error == expected_error
    if channel == "general":
        assert calls == []
        return
    assert len(calls) == 1
    assert calls[0][0] == [str(runtime_session.TOOL_DIR / "v2" / "bin" / "codeteam2"), "say",
                           str(team.manifest), "reports", "Director", "REPORT", "today.md", "report text"]
    assert calls[0][1].get("env") is None or calls[0][1]["env"] == runtime_session.ports.env
    assert output.getvalue() == "saved /x/today.md\n"
    calls.clear()
    result.returncode = 1
    result.stderr = "report failed"
    with pytest.raises(SystemExit) as exc:
        runtime_session.cmd_say(team, args)
    assert str(exc.value) == "report failed"
    assert len(calls) == 1
