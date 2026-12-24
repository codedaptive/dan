# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.adapters.files import LocalFiles
from dan.landing.approval.inspect import cmd_show
from dan.landing.records.lines import append_row
from dan.model.errors import JjError
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import landing_case  # noqa: F401


@pytest.mark.parametrize("case", [
    pytest.param("after-publish", id="after-publish"),
    pytest.param("live-squash", id="live-squash"),
    pytest.param("none", id="none"),
])
def test_cmd_show_published(landing_case, tmp_path, capsys, case):
    ports, _ = landing_case
    ports.files = LocalFiles()
    team = SimpleNamespace(v55=True, dir=tmp_path, repo=tmp_path)
    ports.history = SimpleNamespace(resolve_revision=Mock(), show=Mock(return_value="squash diff\n"))
    ports.history_git = Mock(return_value=SimpleNamespace(stdout="member diff\n"))
    if case == "live-squash":
        (team.dir / PUBLISHED_FILE).write_text("not json\n")
        ports.history.resolve_revision.return_value = ("mnop", "squash")
    else:
        ports.history.resolve_revision.side_effect = JjError("change mnop names 0 squashes at refs/wuji/squash/, not one")
        if case == "after-publish":
            append_row(ports.files, team.dir / PUBLISHED_FILE, {"change_id": "mnop", "commit": "base-tip", "landed": "member-merge"})
    args = SimpleNamespace(change="mnop", since_approval=False)
    if case == "none":
        with pytest.raises(SystemExit) as error:
            cmd_show(ports, team, args)
        assert error.value.code == 5
        assert "mnop" in capsys.readouterr().err
        ports.history_git.assert_not_called()
        ports.history.show.assert_not_called()
    else:
        cmd_show(ports, team, args)
        output = capsys.readouterr()
        assert output.err == ""
        if case == "after-publish":
            ports.history_git.assert_called_once_with(["diff", "member-merge^", "member-merge"], team.repo)
            ports.history.show.assert_not_called()
            assert output.out == "member diff\n"
        else:
            ports.history.show.assert_called_once_with(team.repo, "squash", approved=None)
            ports.history_git.assert_not_called()
            assert output.out == "squash diff\n"
