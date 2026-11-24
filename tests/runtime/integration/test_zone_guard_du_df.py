"""Disk-space commands through the real zone guard hook."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,command,exit_code", [
    pytest.param("lane", "du -sh .", 2, id="lane-du"),
    pytest.param("lane", "df -h", 2, id="lane-df"),
    pytest.param("kong", "du -sh .", 2, id="kong-du"),
    pytest.param("kong", "df -h", 2, id="kong-df"),
    pytest.param("lane", "sudo du -sh .", 2, id="lane-sudo-du"),
    pytest.param("kong", "env df -h", 2, id="kong-env-df"),
    pytest.param("lane", "nice du .", 2, id="lane-nice-du"),
    pytest.param("kong", "/usr/bin/du -sh .", 2, id="kong-absolute-du"),
    pytest.param("lane", "bash -c 'df -h'", 2, id="lane-bash-df"),
    pytest.param("lane", "dust", 0, id="lane-dust"),
    pytest.param("lane", "dfx", 0, id="lane-dfx"),
    pytest.param("kong", "dust", 0, id="kong-dust"),
    pytest.param("kong", "dfx", 0, id="kong-dfx"),
])
def test_integration_zone_guard_du_df(session, command, exit_code):
    with tempfile.TemporaryDirectory(prefix="zone-guard-disk-", dir="/private/tmp") as temp:
        home = Path(temp).resolve()
        team = home / "devlop/team-x"
        repo = team / "workcrews/Widget/repo-Widget"
        inside = repo / "packages/Widget/app"
        inside.mkdir(parents=True)
        (team / "team").mkdir()
        (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
        manifest = team / "team.toml"
        manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "packages/Widget"\n')
        env = {key: val for key, val in os.environ.items()
               if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
        env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                    "CODETEAM_MANIFEST": str(manifest),
                    "CODETEAM_SESSION": "Widget" if session == "lane" else "Kong-X"})
        if session == "lane":
            env.update({"CODETEAM_ZONE": "packages/Widget", "CODETEAM_SWT": str(repo)})
        subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True, capture_output=True)
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(inside)}
        result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                                text=True, capture_output=True, env=env, check=False)
        assert result.returncode == exit_code
        if exit_code:
            assert result.stderr == "Zone guard: Disk space is the tools' job: they measure it correctly and clean up. Don't check it, and don't stop work for it.\n"
        else:
            assert result.stderr == ""
