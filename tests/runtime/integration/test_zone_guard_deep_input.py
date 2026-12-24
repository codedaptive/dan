# codechi:test rit
"""Deep input is refused by zone pretool (lane and packages-only) and harness pretool."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import os
from pathlib import Path
import sys

import pytest


@pytest.mark.parametrize("guard,session", [
    pytest.param("zone", "lane", id="deep-zone-lane"),
    pytest.param("zone", "Kong-X", id="deep-zone-packages-only"),
    pytest.param("harness", "lane", id="deep-harness"),
])
def test_deep_input_refused(run_hook, tmp_path, guard, session):
    home = tmp_path / "home"
    repo = home / "devlop/team-x/workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = home / "team.toml"
    manifest.write_text('product = "example"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update(HOME=str(home), **{env_name('CODETEAM_HOME'): str(home / "devlop/codeteam")},
               **{env_name('CODETEAM_MANIFEST'): str(manifest)}, **{env_name('CODETEAM_SESSION'): session})
    if session == "lane":
        env.update(**{env_name('CODETEAM_ZONE'): "app"}, **{env_name('CODETEAM_SWT'): str(repo)})
    hooks = Path(__file__).resolve().parents[3] / "share/claude-hooks"
    command = [sys.executable, str(hooks / f"{guard}-guard.py")]
    if guard == "zone":
        command.append("pretool")
    payload = '{"tool_name":"Bash","tool_input":' + '[' * 200000 + '0' + ']' * 200000 + '}'
    result = run_hook(Path(command[1]), command[2:], input=payload, env=env)
    if guard == "zone":
        assert result.returncode == 2
    else:
        assert '"permissionDecision": "deny"' in result.stdout
