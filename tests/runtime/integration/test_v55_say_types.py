# codechi:test zit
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
    assert str(exc.value) == "type must be one of REQUEST, ANSWER, NOTE, STATUS, BUG, PUSHED, DONE, READY"
