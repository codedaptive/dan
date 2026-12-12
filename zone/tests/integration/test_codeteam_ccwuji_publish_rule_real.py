"""Publish after an ordinary change introduces Jin to a team."""

import os

import pytest

import codeteam_jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_publish_after_adding_jin(ccwuji_sandbox):
    root, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"))
    assert codeteam_jj.setup_repo(
        repo, base="main", integration="integration", zones={"a": ["a"]},
        root_files=("jin.toml",), runs_ccjin=False,
    ) is True
    assert not (repo / "jin.toml").exists()
    request = root / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "jin.toml").write_text('[checks.example]\ncommand = "true"\n')
    ccwuji(request, "save", "add jin")
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=add jin", "--actor", "test")
    ccwuji(repo, "evidence", "add", "approval", squash["commit"], "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    tip = command(repo, "git", "rev-parse", "integration")
    assert command(repo, "git", "show", "integration:jin.toml") == '[checks.example]\ncommand = "true"'
    ccwuji(repo, "evidence", "add", "ccjin-proven", tip, "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    assert command(repo, "git", "rev-parse", "main") == tip
    assert command(repo, "git", "rev-parse", "integration") == tip
