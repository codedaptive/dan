from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("kind", ["RULING", "ruling"])
@pytest.mark.parametrize("team_exists", [False, True], ids=["no-team", "team"])
def test_cmd_say_refuses_ruling(runtime_codeteam, tmp_path, monkeypatch, kind, team_exists):
    # cmd_say reads t.manifest for its mail route (share/codeteam_mail_route.py); a forwarded command is always
    # delivered here, so the route returns False on any machine and never writes the real outbox.
    monkeypatch.setenv("CODETEAM_MAIL_FORWARDED", "1")
    team = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json", manifest=tmp_path / "local-team.toml",
                           assistants={}, links=[])
    if team_exists:
        team.team_file.write_text('{"lanes": {}}')
    args = SimpleNamespace(type=kind, channel="invalid", sender="Orc-Example", to="Designer", text=["hello"])
    with pytest.raises(SystemExit) as exc:
        runtime_codeteam.cmd_say(team, args)
    assert str(exc.value) == "type must be one of REQUEST, ANSWER, NOTE, STATUS, BUG, PUSHED, DONE, READY"
