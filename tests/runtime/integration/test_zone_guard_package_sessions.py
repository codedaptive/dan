"""Packages-only sessions through the real zone guard hook."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def project_tree():
    """A lane repo whose app holds a package.json, and a second package.json outside the team."""
    with tempfile.TemporaryDirectory(prefix="zone-guard-sessions-", dir="/private/tmp") as temp:
        home = Path(temp).resolve()
        team = home / "devlop/team-x"
        repo = team / "workcrews/Widget/repo-Widget"
        inside = repo / "app"
        outside = home / "outside"
        inside.mkdir(parents=True)
        outside.mkdir()
        (inside / "package.json").write_text("{}")
        (outside / "package.json").write_text("{}")
        (team / "team").mkdir()
        (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
        manifest = team / "team.toml"
        manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "."\n')
        subprocess.run(["git", "init", "-q", str(repo)], env=_env(home, manifest, "kong", repo), check=True,
                       capture_output=True)
        yield SimpleNamespace(home=home, repo=repo, inside=inside, outside=outside, manifest=manifest)


def _env(home, manifest, session, repo):
    env = {key: val for key, val in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest),
                "CODETEAM_SESSION": "Kong-X" if session == "kong" else "Widget"})
    if session == "unwalled":
        env.update({"CODETEAM_ZONE": ".", "CODETEAM_SWT": str(repo)})
    return env


@pytest.mark.parametrize("session,tool,value,location,exit_code,token", [
    pytest.param("kong", "Bash", "npm install -g left-pad", "inside", 2, "global", id="kong-global"),
    pytest.param("kong", "Bash", "ls", "inside", 0, "", id="kong-ls"),
    pytest.param("kong", "Bash", "npm install", "inside", 0, "", id="kong-inside-project"),
    pytest.param("kong", "Bash", 'npm install --prefix "x\0y"', "inside", 2, "cannot read the", id="kong-prefix-nul"),
    pytest.param("kong", "Bash", "npm install", "outside", 2, "root", id="kong-outside-project"),
    pytest.param("kong", "Bash", "touch {outside}/x", "inside", 0, "", id="kong-touch-outside"),
    pytest.param("kong", "Edit", "{outside}/x", "inside", 0, "", id="kong-edit-outside"),
    pytest.param("unwalled", "Bash", "npm install -g left-pad", "inside", 2, "global", id="unwalled-global"),
    pytest.param("unwalled", "Bash", "npm install", "outside", 2, "root", id="unwalled-outside-project"),
    pytest.param("unwalled", "Bash", "npm install", "inside", 0, "", id="unwalled-inside-project"),
    pytest.param("unwalled", "Bash", "touch {outside}/x", "inside", 0, "", id="unwalled-touch-outside"),
    pytest.param("kong", "Bash", 'echo "$(echo hi"', "inside", 0, "", id="fc2-unclosed-substitution-control"),
    pytest.param("kong", "Bash", 'echo "$(npm install --prefix "x\0y" -g left-pad)"', "inside", 2, "", id="fc2-substitution-nul"),
    pytest.param("kong", "Bash", 'echo "$(' + "eval " * 300 + "npm install -g left-pad" + ')"',
                 "inside", 2, "", id="fc2-substitution-deep"),
    pytest.param("kong", "Bash", 'echo "' + "$(" * 600 + "npm install -g left-pad" + ")" * 600 + '"',
                 "inside", 2, "", id="fc2-kong-reader-recursion"),
    pytest.param("kong", "Bash", 'echo $(npm install --prefix "x\0y" -g left-pad)',
                 "inside", 2, "", id="fc2-kong-unquoted-nul"),
    pytest.param("kong", "Bash", "echo " + "$(" * 300 + "npm install -g left-pad" + ")" * 300,
                 "inside", 2, "", id="fc2-kong-nested-substitutions"),
])
def test_integration_package_sessions_pretool(project_tree, session, tool, value, location, exit_code, token):
    tree = project_tree
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    key = "command" if tool == "Bash" else "file_path"
    replacement = shlex.quote(str(tree.outside)) if tool == "Bash" else str(tree.outside)
    payload = {"tool_name": tool, "tool_input": {key: value.format(outside=replacement)},
               "cwd": str(tree.inside if location == "inside" else tree.outside)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=_env(tree.home, tree.manifest, session, tree.repo),
                            check=False)
    assert result.returncode == exit_code
    if exit_code:
        assert "Zone guard:" in result.stderr
        assert (str(tree.outside) if token == "root" else token) in result.stderr
    else:
        assert result.stderr == ""
