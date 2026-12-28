# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.process import Result


@pytest.mark.parametrize("refusals, answer", [
    pytest.param(["backporter: blocked", "security: open"], None, id="refused"),
    pytest.param([], {"verb": "promote", "ok": True, "exit": 0, "outcome": "promoted", "lines": [],
                      "branch": "main", "to": "0123456789abcdef0123456789abcdef01234567", "pushed": True,
                      "from": "abcdef0123456789abcdef0123456789abcdef01"}, id="published"),
    pytest.param([], {"verb": "promote", "ok": True, "exit": 0, "outcome": "pushed", "lines": [],
                      "branch": "main", "to": "0123456789abcdef0123456789abcdef01234567", "pushed": True,
                      "from": "abcdef0123456789abcdef0123456789abcdef01"}, id="pushed"),
    pytest.param([], {"verb": "promote", "ok": True, "exit": 0, "outcome": "held",
                      "lines": ["main already holds 0123456789abcdef0123456789abcdef01234567, here and on origin;"
                                " nothing moved or pushed"],
                      "branch": "main", "to": "0123456789abcdef0123456789abcdef01234567", "pushed": False,
                      "from": "abcdef0123456789abcdef0123456789abcdef01"}, id="held"),
])
def test_cmd_publish(runtime_session, tmp_path, capsys, refusals, answer):
    from dan.runtime.doors.publish import cmd_publish

    sha = "0123456789abcdef0123456789abcdef01234567"
    session = runtime_session
    t = SimpleNamespace(repo=tmp_path / "repo", manifest=tmp_path / "team.toml")
    team = object()
    land = SimpleNamespace(Team=Mock(return_value=team),
                           publish_refusals=Mock(return_value=refusals), promote=Mock(return_value=answer))
    session.ports.land_module = Mock(return_value=land)

    def git(request):
        assert request.argv[:4] == ("git", "-C", str(t.repo), "rev-parse")
        assert any("candidate" in arg for arg in request.argv[4:])
        return 0, Result(0, f"{sha}\n".encode())

    session.ports.proc.programs["git"] = git
    if refusals:
        with pytest.raises(SystemExit) as stopped:
            cmd_publish(session, t, SimpleNamespace())
        assert stopped.value.code == 1
        assert capsys.readouterr().out == "backporter: blocked\nsecurity: open\n"
        land.promote.assert_not_called()
    elif answer["outcome"] == "held":
        with pytest.raises(SystemExit) as stopped:
            cmd_publish(session, t, SimpleNamespace())
        assert stopped.value.code == 1
        output = capsys.readouterr().out
        assert output.startswith(f"Held {sha[:12]}")
        assert answer["lines"][0] in output
        assert "Published" not in output
        land.promote.assert_called_once_with(t.repo, "main", sha)
    else:
        cmd_publish(session, t, SimpleNamespace())
        assert capsys.readouterr().out == f"Published {sha[:12]} to main\n"
        land.promote.assert_called_once_with(t.repo, "main", sha)
    session.ports.land_module.assert_called_once_with()
    land.Team.assert_called_once_with(t.manifest, create=False)
    land.publish_refusals.assert_called_once_with(team, "main", "candidate")
