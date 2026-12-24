# codechi:test zit
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command,exit_code", [
    pytest.param("npx cargo publish", 2, id="npx-publish"),
    pytest.param("npx cargo publish --dry-run", 0, id="npx-dry-run"),
    pytest.param("npx --silent cargo publish", 2, id="npx-silent-publish"),
    pytest.param("npx --silent tsc", 0, id="npx-silent-tsc"),
    pytest.param("npx --registry=x tsc", 0, id="npx-registry-tsc"),
    pytest.param("mise -q exec -- cargo publish", 2, id="mise-quiet-publish"),
    pytest.param("mise --cd /tmp exec -- cargo publish", 2, id="mise-cd-publish"),
    pytest.param("mise -q exec -- cargo publish --dry-run", 0, id="mise-quiet-dry-run"),
    pytest.param("mise exec -- cargo publish", 2, id="mise-exec-publish"),
    pytest.param("mise exec -- cargo publish --dry-run", 0, id="mise-exec-dry-run"),
    pytest.param("mise x rust@1.80 -- cargo publish", 2, id="mise-x-publish"),
    pytest.param("mise x rust@1.80 -- cargo publish --dry-run", 0, id="mise-x-dry-run"),
    pytest.param('nix-shell --run "cargo publish"', 2, id="nix-shell-publish"),
    pytest.param('nix-shell --run "cargo publish --dry-run"', 0, id="nix-shell-dry-run"),
    pytest.param("nix-shell -p cargo --run 'cargo publish'", 2, id="nix-shell-package-publish"),
    pytest.param("nix-shell -p cargo --run 'cargo publish --dry-run'", 0, id="nix-shell-package-dry-run"),
])
def test_pretool_cargo_publish(tmp_path, run_hook, team_env, command, exit_code):
    repo, env = team_env(tmp_path, "lane")
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo / "crates/cli")}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if exit_code:
        assert "uploads a release" in result.stderr
    else:
        assert result.stderr == ""
