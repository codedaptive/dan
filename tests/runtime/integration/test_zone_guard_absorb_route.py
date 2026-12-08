import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command,location,repository,exit_code", [
    ("jj absorb", "request", "jj", 2),
    ("jj absorb --into '1111111111111111111111111111111111111111..@'", "request", "jj", 2),
    ("{home}/devlop/codeteam/bin/codeteam-land {home}/devlop/codeteam/teams/example.toml absorb request-one", "request", "jj", 0),
    ("jj absorb", "request", "git", 0),
    ("jj absorb", "zone", "jj", 0),
    ("jj status", "request", "jj", 0),
])
def test_pretool_absorb_route(tmp_path, command, location, repository, exit_code):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    folder = request if location == "request" else team / "zwt/zone"
    (folder / f".{repository}").mkdir(parents=True)
    record = team / "land/wo/request-one.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(request), "workspace": "request-one", "bookmark": "zone/zone",
                                  "zone_boundary": "1111111111111111111111111111111111111111"}))
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command.format(home=home)}, "cwd": str(folder)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    assert result.returncode == exit_code
    if exit_code:
        assert str(request) in result.stderr
        assert f"{home}/devlop/codeteam/bin/codeteam-land {home}/devlop/codeteam/teams/example.toml absorb request-one" in result.stderr
        assert "another lane's folder" not in result.stderr
        assert "JJ:" not in result.stderr
    else:
        assert result.stderr == ""
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
