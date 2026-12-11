import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize(
    "findings, exit_code, recorded, omitted",
    [
        pytest.param(
            [("comments.py:3", "2", "Kind: comment clarify wording"),
             ("more.py:4", "3", "Kind: comment update wording")],
            5, None, None, id="all-comments",
        ),
        pytest.param(
            [("comments.py:3", "2", "Kind: comment clarify wording"),
             ("code.py:7", "1", "Kind: boundary fix access")],
            0, ["code.py:7"], "comments.py:3", id="mixed",
        ),
        pytest.param(
            [("code.py:7", "1", "Kind: boundary fix access")],
            0, ["code.py:7"], None, id="code-only",
        ),
    ],
)
def test_send_back_comment_findings(tmp_path, capsys, findings, exit_code, recorded, omitted):
    cl = setup.load_entry("cl_comment_send_back", run=None, env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "commit", "--allow-empty", "-qm", "base")
    base = setup.git_out(repo, "rev-parse", "main")
    commit = setup.git_out(repo, "commit-tree", f"{base}^{{tree}}", "-p", base,
                           "-m", "squash\n\nWuji-Change-Id: zzzzzzzz")
    setup.git_out(repo, "update-ref", "refs/wuji/squash/app", commit)
    root = tmp_path / "team"
    (root / "zwt" / "app").mkdir(parents=True)
    land = root / "land"
    (land / "approvals").mkdir(parents=True)
    approval = land / "approvals" / "oldapproval.json"
    approval.write_text(json.dumps({"commit_id": "oldapproval", "zone": "app"}))
    team = SimpleNamespace(v55=True, zones={"app": []}, root=root, dir=land, repo=repo,
                           m={"base": "main"}, c=lambda key, default: default, notify=Mock())
    args = SimpleNamespace(change="zzzzzzzz", commit=commit, finding=findings)
    actual_exit = 0
    try:
        cl.cmd_send_back(team, args)
    except SystemExit as exc:
        actual_exit = exc.code
    output = capsys.readouterr()
    text = output.out + output.err
    path = land / "sent-back" / "zzzzzzzz.json"
    assert actual_exit == exit_code
    if recorded is None:
        assert not path.exists()
        assert approval.exists()
        team.notify.assert_not_called()
        assert "comment" in text.lower()
    else:
        assert [finding["where"] for finding in json.loads(path.read_text())["findings"]] == recorded
        assert not approval.exists()
        if omitted:
            assert any(omitted in line and any(word in line.lower() for word in ("left", "omit", "exclud"))
                       for line in text.splitlines())
