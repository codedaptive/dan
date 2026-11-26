"""With the config write_config writes, a request workspace's commit survives `jj git import` after a git ref that
reached it is deleted, whether the ref was a local branch or a branch pushed to the remote and then deleted there: the
commit stays reachable from the workspace and its file stays in the working copy."""

import os
from pathlib import Path
import subprocess

import pytest

import codeteam_jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.skipif(not Path(codeteam_jj.JJ).is_file(), reason="jj is not installed")
@pytest.mark.parametrize("scenario", ["local-branch-deleted", "pushed-then-remote-deleted"])
def test_import_keeps_request_commits(jj_sandbox, tmp_path, monkeypatch, scenario):
    repo = jj_sandbox
    origin = tmp_path / "origin.git"
    request = tmp_path / "request"
    config = tmp_path / "team.toml"
    codeteam_jj.write_config(config, user_name="Test", user_email="test@example.invalid", base_bookmark="zone/test")
    monkeypatch.setenv("JJ_CONFIG", str(config))

    def run(cwd, *args):
        return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    run(tmp_path, "git", "init", "--bare", str(origin))
    run(repo, "git", "init", "-b", "main")
    run(repo, "git", "config", "user.name", "Test")
    run(repo, "git", "config", "user.email", "test@example.invalid")
    (repo / "base").write_text("base\n")
    run(repo, "git", "add", "base")
    run(repo, "git", "commit", "-m", "base")
    run(repo, "git", "remote", "add", "origin", str(origin))
    run(repo, "git", "push", "origin", "main")
    run(repo, codeteam_jj.JJ, "git", "init", "--colocate")
    run(repo, codeteam_jj.JJ, "bookmark", "create", "zone/test", "-r", "main")
    run(repo, codeteam_jj.JJ, "workspace", "add", str(request), "--name", "rwt-req", "-r", "zone/test")
    (request / "work").write_text("request work\n")
    run(request, codeteam_jj.JJ, "commit", "-m", "request work")
    commit = run(request, codeteam_jj.JJ, "log", "--no-graph", "-r", "@-", "-T", "commit_id")
    run(repo, codeteam_jj.JJ, "log", "--no-graph", "-r", "all()", "-T", "commit_id")

    if scenario == "local-branch-deleted":
        run(repo, "git", "branch", "throwaway", commit)
    else:
        run(repo, "git", "push", "origin", f"{commit}:refs/heads/throwaway")
    run(repo, codeteam_jj.JJ, "git", "import")
    if scenario == "local-branch-deleted":
        run(repo, "git", "branch", "-D", "throwaway")
    else:
        run(repo, "git", "push", "origin", "--delete", "throwaway")
    run(repo, codeteam_jj.JJ, "git", "import")

    assert run(request, codeteam_jj.JJ, "log", "--no-graph", "-r", f"present({commit}) & ::@", "-T", "commit_id") == commit
    assert (request / "work").read_text() == "request work\n"
