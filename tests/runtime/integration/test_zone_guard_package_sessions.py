# codechi:test rit
"""Packages-only sessions through the real zone guard hook."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def project_tree(tmp_path_factory):
    """A lane repo whose app holds a package.json, and a second package.json outside the team."""
    home = tmp_path_factory.mktemp("lane")
    team = home / "devlop/team-x"
    repo = team / "workcrews/Widget/repo-Widget"
    inside = repo / "app"
    outside = home / "outside"
    plain = team / "wo/Widget/plain"
    inside.mkdir(parents=True)
    outside.mkdir()
    plain.mkdir(parents=True)
    (plain / "package.json").write_text("{}")
    (inside / "package.json").write_text("{}")
    (outside / "package.json").write_text("{}")
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / "x.toml"
    manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "."\n')
    (repo / ".git").mkdir()
    yield SimpleNamespace(home=home, repo=repo, inside=inside, outside=outside, plain=plain, manifest=manifest)


def _env(home, manifest, session, repo):
    env = {key: val for key, val in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest),
                env_name('CODETEAM_SESSION'): "Kong-X" if session == "kong" else "Widget"})
    if session == "unwalled":
        env.update({env_name('CODETEAM_ZONE'): ".", env_name('CODETEAM_SWT'): str(repo)})
    return env


@pytest.mark.parametrize("session,tool,value,location,exit_code,token", [
    pytest.param("kong", "Bash", "npm install -g left-pad", "inside", 2, "global", id="kong-global"),
    pytest.param("kong", "Bash", "ls", "inside", 0, "", id="kong-ls"),
    pytest.param("kong", "Bash", "npm install", "inside", 0, "", id="kong-inside-project"),
    pytest.param("kong", "Bash", "npm install", "plain", 2,
                 ("would resolve the project root", "team-x/wo/Widget/plain"), id="kong-plain-no-git"),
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
    pytest.param("kong", "Bash", 'echo "$(' + "eval " * 55 + "npm install -g left-pad" + ')"',
                 "inside", 2, "", id="fc2-substitution-deep"),
    pytest.param("kong", "Bash", 'echo "' + "$(" * 600 + "npm install -g left-pad" + ")" * 600 + '"',
                 "inside", 2, "", id="fc2-kong-reader-recursion"),
    pytest.param("kong", "Bash", 'echo $(npm install --prefix "x\0y" -g left-pad)',
                 "inside", 2, "", id="fc2-kong-unquoted-nul"),
    pytest.param("kong", "Bash", "echo " + "$(" * 300 + "npm install -g left-pad" + ")" * 300,
                 "inside", 2, "", id="fc2-kong-nested-substitutions"),
])
@pytest.mark.usefixtures("shallow_stack")
def test_integration_package_sessions_pretool(run_hook, project_tree, session, tool, value, location, exit_code, token):
    tree = project_tree
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    key = "command" if tool == "Bash" else "file_path"
    replacement = shlex.quote(str(tree.outside)) if tool == "Bash" else str(tree.outside)
    payload = {"tool_name": tool, "tool_input": {key: value.format(outside=replacement)},
               "cwd": str(getattr(tree, location))}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=_env(tree.home, tree.manifest, session, tree.repo))
    assert result.returncode == exit_code
    if exit_code:
        assert "Zone guard:" in result.stderr
        tokens = token if isinstance(token, tuple) else (str(tree.outside) if token == "root" else token,)
        for part in tokens:
            assert part in result.stderr
    else:
        assert result.stderr == ""
