"""Kong's recorded fix survives exactly its fold, using real ccwuji and git."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_kong_fold_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("later_save, expected_keep, cut_after_join", [
    pytest.param(False, True, False, id="recorded-fix"),
    pytest.param(True, False, False, id="saved-after-approval"),
    pytest.param(False, True, True, id="cut-after-join"),
])
def test_approve_and_keep_fold(ccwuji_sandbox, tmp_path, monkeypatch, later_save, expected_keep, cut_after_join):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    cl.codeteam_jj.setup_repo(repo, base="main", integration="integration", zones={"app": ["app"]}, runs_ccjin=False)
    team = SimpleNamespace(dir=tmp_path, repo=repo, integration="integration", v55=True, zones=["app"], m={},
                           notify=Mock(), c=lambda key, default: key)

    first = tmp_path / "first"
    ccwuji(repo, "folder", "request", "app", "first", str(first), "--paths", "app", "--actor", "test")
    (first / "app/file").write_text("first\n")
    ccwuji(first, "save", "first")
    ccwuji(first, "join")
    ccwuji(repo, "folder", "remove", str(first), "--actor", "test")
    squash = ccwuji(repo, "squash", "app", "--message=first", "--actor", "test")
    reviewed = squash["commit"]

    fix = tmp_path / "fix"
    if not cut_after_join:
        ccwuji(repo, "folder", "request", "app", "fix-one", str(fix), "--paths", "app", "--actor", "test")
    other = tmp_path / "other"
    ccwuji(repo, "folder", "request", "app", "other", str(other), "--paths", "app", "--actor", "test")
    (other / "app/other").write_text("other\n")
    ccwuji(other, "save", "other")
    ccwuji(other, "join")
    ccwuji(repo, "folder", "remove", str(other), "--actor", "test")
    if cut_after_join:
        ccwuji(repo, "folder", "request", "app", "fix-one", str(fix), "--paths", "app", "--actor", "test")
    (fix / "app/fix").write_text("fix\n")
    ccwuji(fix, "save", "fix")
    tip = command(fix, "git", "rev-parse", "HEAD")

    exit_code = None
    try:
        cl.cmd_approve(team, SimpleNamespace(change=squash["change_id"], commit=reviewed, with_fix="fix-one"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code is None
    record = json.loads((tmp_path / "approvals" / f"{reviewed}.json").read_text())
    assert record["how"] == "review-fix"
    assert record["commit_id"] == record["reviewed"] == reviewed
    assert record["fix_request"] == "fix-one"
    assert record["fix_tip"] == tip
    assert "+++ b/app/fix\n" in record["fix"]
    assert "+fix\n" in record["fix"]
    assert "app/other" not in record["fix"]
    if later_save:
        (fix / "app/fix").write_text("fix\nextra\n")
        ccwuji(fix, "save", "later")
    exit_code = None
    try:
        cl.cmd_fold(team, SimpleNamespace(zone="app", fix="fix-one"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code is None
    assert not fix.exists()
    current = cl.codeteam_jj.resolve_revision(repo, squash["change_id"])[1]
    if expected_keep:
        assert (tmp_path / "approvals" / f"{current}.json").exists()
        folded = json.loads((tmp_path / "approvals" / f"{current}.json").read_text())
        assert (folded["how"], folded["commit_id"], folded["previous"]) == ("re-record-fix", current, reviewed)
    else:
        assert not (tmp_path / "approvals" / f"{current}.json").exists()
        assert team.notify.call_count == 1
        assert team.notify.call_args.args[1] == "REQUEST"


@pytest.mark.parametrize("case, error", [
    pytest.param("missing-request", "does not exist", id="missing-request"),
    pytest.param("wrong-start", "not at or after", id="wrong-start"),
    pytest.param("empty-fix", "changes nothing since", id="empty-fix"),
])
def test_approve_refuses_invalid_fix_request(ccwuji_sandbox, tmp_path, monkeypatch, capsys, case, error):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    cl.codeteam_jj.setup_repo(repo, base="main", integration="integration", zones={"app": ["app"]}, runs_ccjin=False)
    team = SimpleNamespace(dir=tmp_path, repo=repo, integration="integration", v55=True, zones=["app"], m={})
    first = tmp_path / "first"
    ccwuji(repo, "folder", "request", "app", "first", str(first), "--paths", "app", "--actor", "test")
    (first / "app/file").write_text("first\n")
    ccwuji(first, "save", "first")
    ccwuji(first, "join")
    squash = ccwuji(repo, "squash", "app", "--message=first", "--actor", "test")
    reviewed = squash["commit"]
    start = command(repo, "git", "rev-parse", "refs/heads/zone/app")

    source = tmp_path / "source"
    ccwuji(repo, "folder", "request", "app", "source", str(source), "--paths", "app", "--actor", "test")
    (source / "app/fix").write_text("fix\n")
    ccwuji(source, "save", "fix")
    tree = command(source, "git", "rev-parse", "HEAD^{tree}")
    shadow = command(repo, "git", "commit-tree", tree, "-p", reviewed, "-m", "unrelated")
    command(repo, "git", "update-ref", "refs/heads/fix-one", shadow)
    if case == "wrong-start":
        main = command(repo, "git", "rev-parse", "main")
        tip = command(repo, "git", "commit-tree", tree, "-p", main, "-m", "wrong base")
        command(repo, "git", "update-ref", "refs/heads/req/app/fix-one", tip)
    elif case == "empty-fix":
        command(repo, "git", "update-ref", "refs/heads/req/app/fix-one", start)

    exit_code = None
    try:
        cl.cmd_approve(team, SimpleNamespace(change=squash["change_id"], commit=reviewed, with_fix="fix-one"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code not in (None, 0)
    assert error in capsys.readouterr().err
    assert not (tmp_path / "approvals" / f"{reviewed}.json").exists()
