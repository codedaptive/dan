import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,command,workshop,expected", [
    pytest.param("Kong", "rm docs/design/x.md", True, 2, id="kong-rm-design"),
    pytest.param("Kong", "git restore docs/adr/0001.md", True, 2, id="kong-restore-adr"),
    pytest.param("Kong", "git restore -- docs/{design,adr}/x.md", True, 2, id="kong-restore-braces"),
    pytest.param("Kong", "rm -rf docs/{design,adr}/x.md", True, 2, id="kong-rm-braces"),
    pytest.param("Kong", "git add docs/design/x.md" + "{,a}" * 9, True, 2, id="kong-add-brace-overflow"),
    pytest.param("Kong", "git restore -- $UNSET_X/docs/design/x.md", True, 2, id="kong-restore-unresolved"),
    pytest.param("Designer-Dan", "rm -rf $UNSET_X/docs/design", True, 0, id="designer-rm-unresolved"),
    pytest.param("Kong", "rm -rf docs", True, 2, id="kong-rm-docs"),
    pytest.param("Kong", "rm -rf $UNSET_X/docs/design", True, 2, id="kong-rm-unresolved-workshop"),
    pytest.param("Kong", "rm -rf $UNSET_X/docs/design", False, 0, id="kong-rm-unresolved-no-workshop"),
    pytest.param("Kong", "mv docs/design/x.md /tmp/elsewhere.md", True, 2, id="kong-mv-source"),
    pytest.param("Kong", "rm docs/*/x.md", True, 2, id="kong-rm-glob"),
    pytest.param("Kong", "git -C docs rm design/x.md", True, 2, id="kong-git-c-rm"),
    pytest.param("Kong", "bash -c 'rm -rf docs'", True, 2, id="kong-bash-rm-docs"),
    pytest.param("Kong", "ls docs/design", True, 0, id="kong-ls-design"),
    pytest.param("Kong", "touch /tmp/x", True, 0, id="kong-touch-outside"),
    pytest.param("Kong", "rm build/out", True, 0, id="kong-rm-outside"),
    pytest.param("Nagatha", "rm docs/design/x.md", True, 2, id="nagatha-rm-design"),
    pytest.param("Designer-Dan", "rm docs/design/x.md", True, 0, id="designer-rm-design"),
    pytest.param("Kong", "rm -rf docs", False, 0, id="kong-rm-no-workshop"),
])
def test_pretool_workshop_staff(tmp_path, session, command, workshop, expected):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/adr").mkdir()
    (repo / "docs/design/x.md").touch()
    (repo / "docs/adr/0001.md").touch()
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
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True, capture_output=True)
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, cwd=repo, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert "designer" in result.stderr.lower()
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""
