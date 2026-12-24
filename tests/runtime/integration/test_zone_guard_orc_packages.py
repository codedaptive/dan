# codechi:test rit
"""Orchestrator writes against a real manifest and package."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The team tree, built once for the module; no case changes it, and team gives each case a fresh audit log."""
    home = tmp_path_factory.mktemp("orc-packages") / "home"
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
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_SESSION'): "orc", env_name('CODETEAM_MANIFEST'): str(manifest)})
    return repo, env


@pytest.fixture
def team(built):
    # The hook writes only its audit log: remove it. A case sets its session and manifest on its own copy of the env.
    repo, env = built
    (Path(env["HOME"]) / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    return repo, dict(env)


@pytest.mark.parametrize("tool,value,session,manifest,subdir,exit_code,target", [
    ("Edit", "crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("Write", "crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("MultiEdit", "crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("NotebookEdit", "crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("Write", "README", "orc", True, False, 0, None),
    ("Bash", "echo x > crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", "sed -i '' s/a/b/ crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("Bash", "echo x | tee crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", "perl -i -pe s/a/b/ crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("Bash", "cp README crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", "mv README crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", "rm crates/cli/src/main.rs", "orc", True, False, 2, "crates/cli/src/main.rs"),
    ("Bash", "touch crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", "nice -z touch crates/cli/src/new.rs", "orc", True, False, 2, "crates/cli/src/new.rs"),
    ("Bash", 'git add ":(top)"', "orc", True, True, 0, None),
    ("Bash", "git add crates/cli/src/main.rs", "orc", True, False, 0, None),
    ("Bash", "make zone-test-one DIR=crates/cli", "orc", True, False, 0, None),
    ("Bash", "cargo build", "orc", True, False, 0, None),
    ("Bash", "swift build", "orc", True, False, 0, None),
    ("Bash", "xcodebuild test", "orc", True, False, 2, None),
    ("Bash", "python script.py", "orc", True, False, 0, None),
    ("Bash", "git checkout -b feature", "orc", True, False, 0, None),
    ("Bash", "git restore --staged crates/cli/src/main.rs", "orc", True, False, 0, None),
    ("Bash", "git clean -n", "orc", True, False, 0, None),
    ("Bash", "git clean --dry-run -d", "orc", True, False, 0, None),
    ("Bash", "git reset --soft HEAD~1", "orc", True, False, 0, None),
    ("Bash", "git reset HEAD crates/cli/src/main.rs", "orc", True, False, 0, None),
    ("Bash", "git stash list", "orc", True, False, 0, None),
    ("Bash", "git stash show", "orc", True, False, 0, None),
    ("Bash", "git merge feature", "orc", True, False, 0, None),
    ("Bash", "git stash drop", "orc", True, False, 0, None),
    ("Bash", "git stash clear", "orc", True, False, 0, None),
    ("Bash", "git stash create", "orc", True, False, 0, None),
    ("Bash", "git stash store abc123", "orc", True, False, 0, None),
    ("Bash", "git restore --staged --pathspec-from-file=list.txt", "orc", True, False, 0, None),
    ("Bash", "git reset --pathspec-from-file=list.txt", "orc", True, False, 0, None),
    ("Bash", "git add --pathspec-from-file=list.txt", "orc", True, False, 0, None),
    ("Bash", "git commit --trailer 'Agent: port-coder-1' --trailer 'Model: claude-opus-5-5' --trailer 'Effort: medium' --trailer 'Worktree: wo/cli/agent-a281f88e72316a9ad' --pathspec-from-file=list.txt", "orc", True, False, 0, None),
    ("Edit", "crates/cli/src/main.rs", "Designer-X", True, False, 0, None),
    ("Edit", "crates/cli/src/main.rs", "orc", False, False, 0, None),
])
def test_pretool_orc_packages(run_hook, team, tool, value, session, manifest, subdir, exit_code, target):
    repo, env = team
    env[env_name('CODETEAM_SESSION')] = session
    if not manifest:
        del env[env_name('CODETEAM_MANIFEST')]
    key = "command" if tool == "Bash" else "notebook_path" if tool == "NotebookEdit" else "file_path"
    payload = {"tool_name": tool, "tool_input": {key: value if tool == "Bash" else str(repo / value)},
               "cwd": str(repo / "docs" if subdir else repo)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if target:
        assert f"`{repo / target}`" in result.stderr
        assert "`crates/cli` is a code package folder" in result.stderr
        assert "lane cli's" in result.stderr
    elif exit_code:
        assert len(result.stderr.splitlines()) == 1
        assert "ccjin" in result.stderr
    else:
        assert result.stderr == ""
    log = Path(env["HOME"]) / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
