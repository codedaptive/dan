import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("history,cwd,command,expected", [
    ("ccwuji", "own", "ccwuji status", 0),
    ("ccwuji", "own", 'ccwuji save "fix the thing"', 0),
    ("ccwuji", "own", "ccwuji need zone/a.py", 2),
    ("ccwuji", "own", "ccwuji undo", 2),
    ("ccwuji", "own", "ccwuji resolve", 0),
    ("ccwuji", "own", "ccwuji absorb", 0),
    ("ccwuji", "other", "ccwuji status", 2),
    ("ccwuji", "other", 'ccwuji save "fix the thing"', 2),
    ("ccwuji", "other", "ccwuji need zone/a.py", 2),
    ("ccwuji", "other", "ccwuji undo", 2),
    ("ccwuji", "other", "ccwuji resolve", 2),
    ("ccwuji", "other", "ccwuji absorb", 2),
    ("ccwuji", "other", "ccwuji log", 0),
    ("ccwuji", "other", "ccwuji stats", 0),
    ("ccwuji", "other", "ccwuji help", 0),
    ("ccwuji", "other", "ccwuji --help", 0),
    ("ccwuji", "other", "ccwuji -h", 0),
    ("ccwuji", "other", "ccwuji --version", 0),
    ("ccwuji", "own", "ccwuji join", 2),
    ("ccwuji", "own", "ccwuji snapshot", 2),
    ("ccwuji", "own", "ccwuji folder zone zone p", 2),
    ("ccwuji", "own", "ccwuji sweep", 2),
    ("ccwuji", "own", "ccwuji restore 1 refs/heads/zone/zone", 2),
    ("ccwuji", "own", "ccwuji squash zone", 2),
    ("ccwuji", "own", "ccwuji withdraw", 2),
    ("ccwuji", "own", "ccwuji rereview", 2),
    ("ccwuji", "own", "ccwuji would-merge", 2),
    ("ccwuji", "own", "ccwuji land abc", 2),
    ("ccwuji", "own", "ccwuji commit-files validation/jin --message m", 2),
    ("ccwuji", "own", "ccwuji back-out", 2),
    ("ccwuji", "own", "ccwuji publish", 2),
    ("ccwuji", "own", "ccwuji evidence add approval abc", 2),
    ("ccwuji", "own", "ccwuji after-publish zone", 2),
    ("ccwuji", "own", "ccwuji guard install", 2),
    ("ccwuji", "own", "ccwuji guard-hook pre-push", 2),
    ("ccwuji", "own", "ccwuji init", 2),
    ("ccwuji", "own", "ccwuji bisect", 2),
    ("ccwuji", "own", "ccwuji disk", 2),
    ("ccwuji", "own", "ccwuji install", 2),
    ("ccwuji", "own", "ccwuji uninstall", 2),
    ("ccwuji", "own", "ccwuji frobnicate", 2),
    ("ccwuji", "own", "ccwuji status --actor me", 0),
    ("ccwuji", "own", "ccwuji log --actor me", 0),
    ("ccwuji", "own", "ccwuji save --actor me", 2),
    ("ccwuji", "own", "ccwuji absorb --actor me", 2),
    ("ccwuji", "own", "ccwuji resolve --actor me", 2),
    ("ccwuji", "own", "ccwuji save --actor=me", 2),
    ("ccwuji", "other", "ccwuji log --actor me", 0),
    ("ccwuji", "other", "ccwuji stats --actor me", 0),
    ("ccwuji", "other", "ccwuji help --actor me", 0),
    ("ccwuji", "other", "ccwuji --version --actor me", 0),
    ("ccwuji", "other", "ccwuji --help --actor me", 0),
    ("ccwuji", "other", "ccwuji status --actor me", 2),
    ("ccwuji", "own", "/usr/local/bin/ccwuji join", 2),
    pytest.param("absent", "own", "ccwuji join", 2, id="absent-history-join"),
])
def test_pretool_ccwuji_verbs(tmp_path, history, cwd, command, expected):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    other = team / "wo/other/x"
    other.mkdir(parents=True)
    (team / "team.toml").write_text('[land]\nhistory = "ccwuji"\n' if history == "ccwuji" else "")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(request if cwd == "own" else other)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    assert bool(result.stderr) == (expected == 2)
