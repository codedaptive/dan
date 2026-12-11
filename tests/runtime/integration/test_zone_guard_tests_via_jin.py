import json
import os
from pathlib import Path

import pytest

from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,command,exit_code,token", [
    pytest.param("lane", "python3 -m pytest tests/x.py", 2,
                 "ccjin run -- python3 -m pytest tests/x.py", id="lane-python-pytest"),
    pytest.param("lane", "cargo test", 2, None, id="lane-cargo"),
    pytest.param("lane", "go test ./...", 2, None, id="lane-go"),
    pytest.param("lane", "swift test", 2, None, id="lane-swift"),
    pytest.param("lane", "npx vitest run", 2, None, id="lane-vitest"),
    pytest.param("lane", "npm test", 2, None, id="lane-npm"),
    pytest.param("lane", "true && pytest -q", 2, None, id="lane-segment"),
    pytest.param("lane", "ccjin run -- python3 -m pytest tests/x.py", 0, None, id="lane-ccjin"),
    pytest.param("lane", "make zone-test-one DIR=crates/cli", 0, None, id="lane-zone-test-one"),
    pytest.param("staff", "pytest", 2, None, id="staff-pytest"),
    pytest.param("none", "pytest", 0, None, id="no-session"),
])
def test_pretool_tests_via_jin(tmp_path, session, command, exit_code, token):
    home = tmp_path / "home"
    root = home / "devlop/team-product"
    repo = root / "workcrews/cli/repo-cli"
    (repo / "crates/cli").mkdir(parents=True)
    (repo / ".git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n"
                        '[land]\nroot_files = ["jin.toml"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest)})
    if session != "none":
        env["CODETEAM_SESSION"] = "cli" if session == "lane" else "Kong-X"
    if session == "lane":
        env.update({"CODETEAM_ZONE": "crates/cli", "CODETEAM_SWT": str(repo)})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if exit_code:
        assert len(result.stderr.splitlines()) == 1
        if token:
            assert token in result.stderr
    else:
        assert result.stderr == ""
