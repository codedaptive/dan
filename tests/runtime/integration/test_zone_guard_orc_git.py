"""Orchestrator git commands against a real manifest and package."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture
def team(tmp_path):
    home = tmp_path / "home"
    root = home / "devlop/team-product"
    repo = root / "wo/orc/request"
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / "crates/cli/Cargo.toml").touch()
    (repo / "docs").mkdir()
    (repo / ".git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_SESSION": "orc", "CODETEAM_MANIFEST": str(manifest)})
    return repo, env


@pytest.mark.parametrize("command,subdir,existing,exit_code", [
    ("git rm crates/cli/src/main.rs", False, False, 2),
    ("git mv crates/cli/src/main.rs crates/cli/src/b.rs", False, False, 2),
    ("git rm -r .", False, False, 2),
    ("git rm -r :/", True, False, 2),
    ('git rm ":(literal)crates/cli/src/main.rs"', False, False, 2),
    ('git rm -r ":(glob)crates/cli/*"', False, False, 2),
    ('git rm -r ":(top)"', True, False, 2),
    ('git rm ":/crates/cli/src/main.rs"', True, False, 2),
    ('git rm "*" ":!crates/cli"', True, False, 0),
    ("git restore crates/cli/src/main.rs", False, False, 2),
    ("git checkout -- crates/cli/src/main.rs", False, False, 2),
    ("git checkout HEAD -- crates/cli/src/main.rs", False, False, 2),
    ("git reset --hard HEAD~1", False, False, 2),
    ("git stash pop", False, False, 2),
    ("git stash apply", False, False, 2),
    ('git restore -- ":(top)crates/cli/src/main.rs"', True, False, 2),
    ("git checkout crates/cli/src/main.rs", False, True, 2),
    ('git -C "{repo}" clean -fdx', "outside", False, 2),
    ("git checkout main", False, False, 0),
    ("git restore docs/x.md", False, False, 0),
    ("git restore crates/cli/src/main.rs -- docs/x.md", False, False, 2),
    ("git checkout crates/cli/src/gone.rs", False, False, 2),
    ("git clean -fd", True, False, 2),
    ("git stash", False, False, 2),
    ("git stash -u", False, False, 2),
    ("git stash -m wip", False, False, 2),
    ("git stash push", False, False, 2),
    ("git stash push -k", False, False, 2),
    ("git stash save wip", False, False, 2),
    ("git stash push crates/cli/src/main.rs", False, False, 2),
    ("git stash push -- crates/cli/src/main.rs", False, False, 2),
    ("git stash -- crates/cli/src/main.rs", False, False, 2),
    ("git stash push -m note crates/cli/src/main.rs", False, False, 2),
    ("git stash -m x pop", False, False, 2),
    ("git stash branch tmp", False, False, 2),
    ('git stash push -- ":(top)crates/cli/src/main.rs"', True, False, 2),
    ("git stash push -- docs/x.md", False, False, 0),
    ("git stash push docs/x.md", False, False, 0),
    ("git stash push -m crates/cli/x docs/x.md", False, False, 0),
    ("git rm --pathspec-from-file=list.txt", False, False, 2),
    ("git rm --pathspec-from-file list.txt", False, False, 2),
    ("git mv --pathspec-from-file=list.txt", False, False, 2),
    ("git restore --pathspec-from-file=list.txt", False, False, 2),
    ("git restore --pathspec-from-file list.txt", False, False, 2),
    ("git checkout HEAD --pathspec-from-file=list.txt", False, False, 2),
    ("git checkout HEAD --pathspec-from-file list.txt", False, False, 2),
    ("git stash push --pathspec-from-file=docs/list.txt", False, False, 2),
    ("git stash push --pathspec-from-file list.txt", False, False, 2),
    ("git restore --pathspec-from-file=list.txt", True, False, 2),
])
def test_pretool_orc_git(team, tmp_path, command, subdir, existing, exit_code):
    repo, env = team
    if existing:
        (repo / "crates/cli/src/main.rs").write_text("existing file\n")
    cwd = tmp_path if subdir == "outside" else repo / "docs" if subdir else repo
    payload = {"tool_name": "Bash", "tool_input": {"command": command.format(repo=repo)}, "cwd": str(cwd)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    assert result.returncode == exit_code
    if exit_code:
        assert "crates/cli" in result.stderr
        assert "lane cli" in result.stderr
    else:
        assert result.stderr == ""
    log = Path(env["HOME"]) / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
