import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("edited,tool,path,record_bookmark,exit_code", [
    pytest.param(True, "Write", "other/Generated.swift", "zone/zone", 0, id="edited-write-generated"),
    pytest.param(True, "Bash", "other/Generated.swift", "zone/zone", 0, id="edited-bash-generated"),
    pytest.param(False, "Write", "other/Generated.swift", "zone/zone", 2, id="unedited-generated"),
    pytest.param(True, "Write", "other/unlisted.txt", "zone/zone", 2, id="edited-unlisted"),
    pytest.param(True, "Write", "orc/Gen.swift", "zone/zone", 2, id="edited-orchestrator-owned"),
    pytest.param(True, "Write", "other/Generated.swift", None, 2, id="missing-record"),
    pytest.param(True, "Write", "other/Generated.swift", "zone/nope", 2, id="jj-fails"),
])
def test_pretool_generated_writes(tmp_path, edited, tool, path, record_bookmark, exit_code):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    (team / "team.toml").write_text(
        'orchestrator_owns = ["orc/Gen.swift"]\n'
        '[land]\ngenerated = { "other/Generated.swift" = ["zone/schema.json"], '
        '"orc/Gen.swift" = ["zone/schema.json"] }\n'
    )
    jj = ["jj", "--config", "user.name=Test", "--config", "user.email=test@example.invalid"]
    subprocess.run(jj + ["git", "init", str(request)], env=env, check=True, capture_output=True, text=True)
    for name in ("zone/schema.json", "other/Generated.swift", "other/unlisted.txt", "orc/Gen.swift"):
        target = request / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("base\n")
    for args in (("describe", "-m", "base"), ("bookmark", "create", "zone/zone"), ("new",)):
        subprocess.run(jj + list(args), cwd=request, env=env, check=True, capture_output=True, text=True)
    if record_bookmark is not None:
        record = team / "land/wo/request-one.json"
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"tree": str(request), "workspace": "rwt-request-one",
                                      "bookmark": record_bookmark}))
    if edited:
        (request / "zone/schema.json").write_text("edited\n")
    tool_input = ({"file_path": str(request / path)} if tool == "Write"
                  else {"command": f"echo x > {path}"})
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == exit_code
    if exit_code:
        assert str(request / path) in result.stderr
    else:
        assert result.stderr == ""
