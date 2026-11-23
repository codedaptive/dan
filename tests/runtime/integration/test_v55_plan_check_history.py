import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "history,committed_planned,untracked_planned,expected_exit,expected_unplanned",
    [
        ("mr", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("jj", [], [], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("mr", ["café.txt"], ["naïve.txt"], 1, {"committed.txt", "working.txt", "new.txt"}),
        ("git", [], [], 2, None),
    ],
    ids=["mr", "jj", "mr-non-ascii", "invalid-history"],
)
def test_plan_check_history(tmp_path, history, committed_planned, untracked_planned, expected_exit, expected_unplanned):
    tree = tmp_path / "repo"
    tree.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_"))}
    env.update(
        HOME=str(home), CODETEAM_HOME=str(home / "codeteam"), JJ_CONFIG=str(config),
        JJ_USER="Test User", JJ_EMAIL="test@example.invalid", SSH_AUTH_SOCK=str(tmp_path / "dummy.sock"),
        GIT_SSH_COMMAND="codeteam-own timeout -o BatchMode=yes", GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="Test User", GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test User", GIT_COMMITTER_EMAIL="test@example.invalid",
    )

    def run(*args):
        subprocess.run(args, cwd=tree, env=env, check=True, capture_output=True, text=True)

    if history != "jj":
        run("git", "init", "-b", "zone/cli")
    else:
        run("jj", "git", "init")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    for name in ["planned.txt", "committed.txt", "working.txt", *committed_planned]:
        (tree / name).write_text("base\n")
    if history != "jj":
        run("git", "add", ".")
        run("git", "commit", "-m", "base")
        run("git", "switch", "-c", "request")
    else:
        run("jj", "commit", "-m", "base")
        run("jj", "bookmark", "create", "base", "-r", "@-")
    for name in ["planned.txt", "committed.txt", *committed_planned]:
        (tree / name).write_text("changed\n")
    if history != "jj":
        run("git", "add", "planned.txt", "committed.txt", *committed_planned)
        run("git", "commit", "-m", "request change")
    else:
        run("jj", "commit", "-m", "request change")
    (tree / "working.txt").write_text("changed\n")
    (tree / "new.txt").write_text("untracked\n")
    for name in untracked_planned:
        (tree / name).write_text("untracked\n")
    (tree / ".test-record-preflight-plan.jsonl").write_text(
        json.dumps({"time": "2026-01-02T03:04:05+00:00",
                    "files": ["planned.txt", *committed_planned, *untracked_planned]}) + "\n"
    )
    team = tmp_path / "team"
    wo_dir = team / "land/wo"
    wo_dir.mkdir(parents=True)
    record = {"tree": str(tree), "zone": "cli"}
    if history == "jj":
        record["bookmark"] = "base"
    (wo_dir / "job.json").write_text(json.dumps(record))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "test"\nrepo = {json.dumps(str(tree))}\nbase = "base"\n'
        f'worktree_root = {json.dumps(str(team))}\n[land]\nv55 = true\n'
        + (f'history = "{history}"\n' if history != "jj" else "")
    )
    coordinator = tmp_path / "coordinator"
    coordinator.mkdir()
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[3] / "bin/codeteam"),
         "plan-check", str(manifest), "job"],
        cwd=coordinator, env=env, capture_output=True, text=True,
    )
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    if expected_exit == 2:
        assert any(line.startswith("plan-check: ") and "history" in line for line in result.stderr.splitlines())
        assert "Traceback" not in result.stderr
        assert not (team / "land/findings").exists()
    else:
        assert {line.removeprefix("unplanned-file ").split(":", 1)[0]
                for line in result.stdout.splitlines() if line.startswith("unplanned-file ")} == expected_unplanned
