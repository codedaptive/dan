import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,tool,path,command,workshop,agent_id,expected", [
    pytest.param("orc", "Edit", "docs/design/x.md", "", True, "", 2, id="orc-edit-design"),
    pytest.param("orc", "Write", "docs/adr/0001-x.md", "", True, "", 2, id="orc-write-adr"),
    pytest.param("orc", "Bash", "docs/design/x.md", "tee", True, "", 2, id="orc-tee-design"),
    pytest.param("orc", "Bash", "docs/design/x.md", "git-add", True, "", 2, id="orc-git-add-design"),
    pytest.param("Widget", "Edit", "docs/design/x.md", "", True, "", 2, id="lane-edit-design"),
    pytest.param("Kong", "Edit", "docs/design/x.md", "", True, "", 2, id="kong-edit-design"),
    pytest.param("Nagatha", "Edit", "docs/design/x.md", "", True, "", 2, id="nagatha-edit-design"),
    pytest.param("Designer-Dan", "Edit", "docs/design/x.md", "", True, "", 0, id="designer-edit-design"),
    pytest.param("Designer-Dan", "Edit", "docs/design/x.md", "", True, "a1", 0, id="designer-subagent"),
    pytest.param("orc", "Edit", "docs/other.md", "", True, "", 0, id="orc-edit-other"),
    pytest.param("orc", "Edit", "docs/design/x.md", "", False, "", 0, id="orc-no-workshop"),
    pytest.param("Kong", "Edit", "docs/design/x.md", "", False, "", 0, id="kong-no-workshop"),
])
def test_pretool_workshop_files(tmp_path, session, tool, path, command, workshop, agent_id, expected):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/adr").mkdir()
    (repo / "docs/other.md").touch()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / "team.toml"
    manifest.write_text(
        f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        + ('workshop_files = ["docs/design/", "docs/adr/"]\n' if workshop else "")
        + '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": session})
    if session == "Widget":
        env.update({"CODETEAM_ZONE": ".", "CODETEAM_SWT": str(repo)})
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True, capture_output=True)
    target = str(repo / path)
    if command == "tee":
        tool_input = {"command": f"tee {shlex.quote(target)}"}
    elif command == "git-add":
        tool_input = {"command": f"git add {shlex.quote(path)}"}
    else:
        tool_input = {"file_path": target}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    if agent_id:
        payload["agent_id"] = agent_id
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, cwd=repo, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert "designer" in result.stderr.lower()
        assert (path if command == "git-add" else target) in result.stderr
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""
