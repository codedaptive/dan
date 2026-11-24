"""In real colocated jj workspaces the clean check drops a landing-set member's merge partner staged files
and keeps the member's own changes, a partner file edited on disk, a one-parent @'s staged edit and the
partner files of a two-parent @ outside a set."""

import importlib
import json
import os
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

# Dropped from sys.modules around each test so each case imports them fresh
# (as test_codeteam_jj_folder_sparse_fs.py does).
MODULES = ("codeteam_jj_seen_changes", "codeteam_jj_git_noise", "codeteam_jj_at_parents", "codeteam_partner_delta",
           "codeteam_set_member", "codeteam_jj_folder_sparse", "codeteam_jj", "team_jj_config")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    jj_bin = "/opt/homebrew/bin/jj"
    if not os.access(jj_bin, os.X_OK):
        pytest.skip("jj is not executable")
    for key in list(os.environ):
        monkeypatch.delenv(key)
    for key, value in {
        "PATH": "/opt/homebrew/bin:/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    config = tmp_path / "jj-config.toml"
    config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n[ui]\neditor = "false"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    repo, ws = tmp_path / "repo", tmp_path / "ws"
    (repo / "src").mkdir(parents=True)
    (repo / "src/a.txt").write_text("source\n")
    (repo / "docs").mkdir()
    (repo / "docs/b.txt").write_text("docs\n")

    def git(*args, cwd):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    def jj(*args, cwd):
        return subprocess.run([jj_bin, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q", "-b", "main", cwd=repo)
    git("add", ".", cwd=repo)
    git("commit", "-qm", "initial", cwd=repo)
    jj("git", "init", "--colocate", cwd=repo)
    jj("workspace", "add", str(ws), "--name", "ws", "-r", "main", "--sparse-patterns", "empty", cwd=repo)
    jj("sparse", "set", "--add", "src", cwd=ws)
    for name in MODULES:
        sys.modules.pop(name, None)
    try:
        yield ws, git, jj, importlib.import_module("codeteam_jj_seen_changes").jj_seen_changes
    finally:
        for name in MODULES:
            sys.modules.pop(name, None)


@pytest.mark.parametrize("case,expected,member", [
    pytest.param("clean", None, True, id="clean-two-parent-merge"),
    pytest.param("partner-disk", "src/p.txt", True, id="partner-file-edited-on-disk"),
    pytest.param("own-staged", "src/a.txt", True, id="own-staged-edit-in-merge"),
    pytest.param("own-staged-partner", "src/p.txt", True, id="own-staged-edit-on-partner-path"),
    pytest.param("one-parent", "src/a.txt", False, id="one-parent-staged-edit"),
    pytest.param("outside-set", "src/p.txt", False, id="two-parent-outside-set"),
])
def test_jj_seen_changes_merge(workspace, case, expected, member):
    ws, git, jj, seen_changes = workspace
    if member:
        record = ws.parent / "wo" / "ws.json"
        record.parent.mkdir()
        record.write_text(json.dumps({"tree": str(ws), "v55_set": "S"}))
    if case != "one-parent":
        jj("new", "main", "-m", "partner", cwd=ws)
        (ws / "src/p.txt").write_text("partner\n")
        partner = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", "main", "-m", "own", cwd=ws)
        own = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", own, partner, cwd=ws)
        parents = jj("log", "-r", "@", "--no-graph", "-T",
                     'parents.map(|p| p.commit_id()).join("\\n")', cwd=ws).splitlines()
        assert parents == [own, partner]
        assert git("rev-parse", "HEAD", cwd=ws).strip() == own
    if case == "partner-disk":
        (ws / "src/p.txt").write_text("edited partner\n")
    if case in ("own-staged", "one-parent"):
        (ws / "src/a.txt").write_text("edited own\n")
        git("add", "src/a.txt", cwd=ws)
    if case == "own-staged-partner":
        (ws / "src/p.txt").write_text("edited own\n")
        git("add", "src/p.txt", cwd=ws)
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=ws).split("\0")
    tracked, untracked = seen_changes(ws, ("src",), untracked, git)
    assert untracked == []
    if expected is None:
        assert tracked == []
    else:
        assert expected in tracked
