# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.process import Result


@pytest.mark.parametrize("refusals", [
    pytest.param(["backporter: blocked", "security: open"], id="refused"),
    pytest.param([], id="clean"),
])
def test_cmd_publish(runtime_session, tmp_path, capsys, refusals):
    from dan.runtime.doors.publish import cmd_publish

    sha = "0123456789abcdef0123456789abcdef01234567"
    session = runtime_session
    t = SimpleNamespace(repo=tmp_path / "repo", manifest=tmp_path / "team.toml")
    team = object()
    land = SimpleNamespace(Team=Mock(return_value=team),
                           publish_refusals=Mock(return_value=refusals), ccwuji=Mock())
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
        land.ccwuji.assert_not_called()
    else:
        cmd_publish(session, t, SimpleNamespace())
        land.ccwuji.assert_called_once_with(["promote", "main", sha], t.repo)
    session.ports.land_module.assert_called_once_with()
    land.Team.assert_called_once_with(t.manifest, create=False)
    land.publish_refusals.assert_called_once_with(team, "main", "candidate")
