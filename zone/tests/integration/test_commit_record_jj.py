import os
from pathlib import Path
import subprocess

import pytest

pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not os.access("/opt/homebrew/bin/jj", os.X_OK), reason="jj is not executable"),
]

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "bin" / "zone-tool"
JJ = "/opt/homebrew/bin/jj"
RUN_BOUND = 300


@pytest.fixture
def workspace(tmp_path):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_")) and k != "GROUP"}
    config = tmp_path / "jj-config.toml"
    config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n[ui]\neditor = "false"\n')
    env.update(HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               SSH_AUTH_SOCK=str(tmp_path / "agent.sock"), JJ_CONFIG=str(config),
               XDG_CONFIG_HOME=str(tmp_path / "xdg"), CODETEAM_QUEUE_DIR=str(tmp_path / "queue"))
    env.pop("CODETEAM_BUILDQ_LAUNCH", None)
    repo = tmp_path / "repo"
    repo.mkdir()
    ws = tmp_path / "ws"

    def run(args, cwd, *, check=True, run_env=None):
        return subprocess.run(args, cwd=cwd, env=env if run_env is None else run_env,
                              text=True, capture_output=True, check=check, timeout=RUN_BOUND)

    def git(cwd, *args):
        return run(["git", *args], cwd).stdout.strip()

    def jj(cwd, *args):
        return run([JJ, *args], cwd).stdout.strip()

    git(repo, "init", "-q", "-b", "main")
    (repo / "src").mkdir()
    (repo / "docs").mkdir()
    (repo / "src" / "a.txt").write_text("source\n")
    (repo / "docs" / "b.txt").write_text("docs\n")
    git(repo, "add", "src/a.txt", "docs/b.txt")
    git(repo, "commit", "-qm", "initial")
    jj(repo, "git", "init", "--colocate")
    jj(repo, "workspace", "add", str(ws), "--name", "ws", "-r", "main", "--sparse-patterns", "empty")
    jj(ws, "sparse", "set", "--add", "src")
    (ws / "cargo-target" / "debug").mkdir(parents=True)
    (ws / "cargo-target" / "debug" / "out").write_text("build output\n")

    def tool(*args, no_config=False):
        run_env = env.copy()
        if no_config:
            run_env.pop("JJ_CONFIG", None)
            run_env.pop("CODETEAM_MANIFEST", None)
        return run([str(TOOL), *args], ws, check=False, run_env=run_env)

    return ws, git, jj, tool


def run_and_answer(tool, *, no_config=False):
    args = ("test", "--cached", "--key", "k", "--", "sh", "-c", "exit 0")
    initial = tool(*args, no_config=no_config)
    assert initial.returncode == 0, initial.stderr
    return tool(*args, no_config=no_config)


def test_sparse_clean_pass_logs_at_unchanged_git_and_jj_parent_commit(workspace):
    ws, git, jj, tool = workspace
    before = git(ws, "rev-parse", "HEAD")
    result = run_and_answer(tool)
    assert result.returncode == 0, result.stderr
    assert "logged as unit evidence" in result.stdout and "not logged as unit evidence" not in result.stdout
    answer = tool("commit-record", "HEAD")
    assert answer.returncode == 0, answer.stdout + answer.stderr
    assert answer.stdout.startswith("PASS ")
    after = git(ws, "rev-parse", "HEAD")
    assert before == after
    assert after == jj(ws, "--ignore-working-copy", "log", "-r", "@-", "--no-graph", "-T", "commit_id")
    assert after in answer.stdout


def test_sparse_tracked_edit_is_not_logged(workspace):
    ws, _, _, tool = workspace
    (ws / "src" / "a.txt").write_text("edited\n")
    result = run_and_answer(tool)
    assert result.returncode == 0, result.stderr
    assert "not logged as unit evidence" in result.stdout
    assert tool("commit-record", "HEAD").returncode == 2


def test_missing_jj_config_falls_back_to_git_and_is_not_logged(workspace):
    _, _, _, tool = workspace
    result = run_and_answer(tool, no_config=True)
    assert result.returncode == 0, result.stderr
    assert "not logged as unit evidence" in result.stdout
    assert tool("commit-record", "HEAD", no_config=True).returncode == 2
