# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.adapters.files import LocalFiles
from dan.landing.approval.inspect import cmd_show
from dan.landing.records.lines import append_row
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case, change, since, code, out", [
    pytest.param("after-publish", "mnop", False, None, "member diff\n", id="after-publish"),
    pytest.param("live-squash", "mnop", False, None, "squash diff\n", id="live-squash"),
    pytest.param("none", "mnop", False, 5, "", id="none"),
    pytest.param("other-fault", "deadbeef", False, 1, "", id="other-fault"),
    pytest.param("after-publish", "mnop", True, 5, "mnop: published; no approval diff\n", id="since-approval"),
])
def test_cmd_show_published(history, tmp_path, capsys, case, change, since, code, out):
    ports = folder_case()
    ports.files = LocalFiles()
    team = SimpleNamespace(cfg={"enabled": True}, dir=tmp_path, repo=tmp_path)
    ports.history = history
    history.show = Mock(return_value="squash diff\n")
    ports.history_git = Mock(return_value=SimpleNamespace(stdout="member diff\n"))
    if case == "live-squash":
        (team.dir / PUBLISHED_FILE).write_text("not json\n")
        history.resolve_revision = Mock(return_value=("mnop", "squash"))
    if case == "after-publish":
        append_row(ports.files, team.dir / PUBLISHED_FILE, {"change_id": "mnop", "commit": "base-tip", "landed": "member-merge"})
    args = SimpleNamespace(change=change, since_approval=since)
    if code is not None:
        with pytest.raises(SystemExit) as error:
            cmd_show(ports, team, args)
        assert error.value.code == code
        err = capsys.readouterr().err
        if out:
            assert err == out
        assert err.startswith(f"show {change}: ") if code == 1 else err.startswith(f"{change}: ")
        ports.history_git.assert_not_called()
        history.show.assert_not_called()
        return
    cmd_show(ports, team, args)
    output = capsys.readouterr()
    assert output.err == ""
    assert output.out == out
    if case == "after-publish":
        ports.history_git.assert_called_once_with(["diff", "member-merge^", "member-merge"], team.repo)
        history.show.assert_not_called()
    else:
        history.show.assert_called_once_with(team.repo, "squash", approved=None)
        ports.history_git.assert_not_called()
