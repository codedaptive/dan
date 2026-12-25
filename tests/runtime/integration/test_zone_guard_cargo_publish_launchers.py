# codechi:test zit
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("command,exit_code,token", [
    pytest.param("npx cargo publish", 2, "uploads a release", id="npx-publish"),
    pytest.param("npx cargo publish --dry-run", 0, None, id="npx-dry-run"),
    pytest.param("npx --silent cargo publish", 2, "uploads a release", id="npx-silent-publish"),
    pytest.param("npx --silent tsc", 0, None, id="npx-silent-tsc"),
    pytest.param("npx --registry=x tsc", 0, None, id="npx-registry-tsc"),
    pytest.param("mise -q exec -- cargo publish", 2, "uploads a release", id="mise-quiet-publish"),
    pytest.param("mise --cd /tmp exec -- cargo publish", 2, "uploads a release", id="mise-cd-publish"),
    pytest.param("mise -q exec -- cargo publish --dry-run", 0, None, id="mise-quiet-dry-run"),
    pytest.param("mise exec -- cargo publish", 2, "uploads a release", id="mise-exec-publish"),
    pytest.param("mise exec -- cargo publish --dry-run", 0, None, id="mise-exec-dry-run"),
    pytest.param("mise x rust@1.80 -- cargo publish", 2, "uploads a release", id="mise-x-publish"),
    pytest.param("mise x rust@1.80 -- cargo publish --dry-run", 0, None, id="mise-x-dry-run"),
    pytest.param('nix-shell --run "cargo publish"', 2, "uploads a release", id="nix-shell-publish"),
    pytest.param('nix-shell --run "cargo publish --dry-run"', 0, None, id="nix-shell-dry-run"),
    pytest.param("nix-shell -p cargo --run 'cargo publish'", 2, "uploads a release", id="nix-shell-package-publish"),
    pytest.param("nix-shell -p cargo --run 'cargo publish --dry-run'", 0, None, id="nix-shell-package-dry-run"),
    pytest.param("npx --frobnicate jest", 2, "ccjin prove --level", id="npx-unknown-option"),
    pytest.param("mise --frobnicate exec -- pytest", 2, "ccjin prove --level", id="mise-unknown-option"),
    pytest.param("mise exec cargo test", 2, "ccjin prove --level", id="mise-exec-cargo-test-no-separator"),
    pytest.param("mise x cargo test", 2, "ccjin prove --level", id="mise-x-cargo-test-no-separator"),
    pytest.param("mise --version", 0, None, id="mise-version-control"),
    pytest.param("uv --frobnicate run pytest", 2, "ccjin prove --level", id="uv-unknown-option-control"),
])
def test_pretool_cargo_publish(tmp_path, run_hook, team_env, command, exit_code, token):
    repo, env = team_env(tmp_path, "lane")
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo / "crates/cli")}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if exit_code:
        assert token in result.stderr
    else:
        assert result.stderr == ""
