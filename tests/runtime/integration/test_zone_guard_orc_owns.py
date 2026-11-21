"""Orchestrator-owned paths, judged against a real manifest and package."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("path,exit_code", [
    ("crates/cli/src/main.rs", 2),
    ("scripts/a.sh", 0),
    ("README", 0),
])
def test_pretool_orc_owns(tmp_path, path, exit_code):
    home = tmp_path / "home"
    root = home / "devlop/team-product"
    repo = home / "devlop/repo"
    (root / "team").mkdir(parents=True)
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / "crates/cli/Cargo.toml").touch()
    (repo / ".git").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {
        "orc": {"path": "."}, "cli": {"path": "crates/cli"},
    }}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n"
                        'orchestrator_owns = ["crates/cli", "scripts"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_SESSION": "orc", "CODETEAM_MANIFEST": str(manifest)})
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(repo / path)}, "cwd": str(repo)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    assert result.returncode == exit_code
    if exit_code:
        assert "`crates/cli` is a code package folder" in result.stderr
        assert "lane cli's" in result.stderr
    else:
        assert result.stderr == ""
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
