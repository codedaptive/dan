import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command", [
    pytest.param("mr status", id="status"),
    pytest.param('mr save "fix it"', id="save"),
    pytest.param("mr join", id="join"),
    pytest.param("mr resolve", id="resolve"),
    pytest.param("mr need zone/x", id="need"),
    pytest.param("mr undo", id="undo"),
])
def test_pretool_mr_verbs(tmp_path, command):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    (team / "team.toml").write_text('[land]\nhistory = "mr"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == 0
    assert result.stderr == ""
