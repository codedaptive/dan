import json
from pathlib import Path

import pytest

from test_zone_guard_run_hook import run_hook
from test_zone_guard_team_env import team_env


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,command,exit_code,token", [
    pytest.param("lane", "python3 -m pytest tests/x.py", 2,
                 "ccjin run -- python3 -m pytest tests/x.py", id="lane-python-pytest"),
    pytest.param("lane", "cargo test", 2, None, id="lane-cargo"),
    pytest.param("lane", "go test ./...", 2, None, id="lane-go"),
    pytest.param("lane", "swift test", 2, None, id="lane-swift"),
    pytest.param("lane", "npx vitest run", 2, None, id="lane-vitest"),
    pytest.param("lane", "npm test", 2, None, id="lane-npm"),
    pytest.param("lane", "true && pytest -q", 2, "ccjin run -- pytest -q", id="lane-segment"),
    pytest.param("lane", "ccjin run -- python3 -m pytest tests/x.py", 0, None, id="lane-ccjin"),
    pytest.param("lane", "make zone-test-one DIR=crates/cli", 0, None, id="lane-zone-test-one"),
    pytest.param("staff", "pytest", 2, None, id="staff-pytest"),
    pytest.param("none", "pytest", 0, None, id="no-session"),
    pytest.param("lane", "parallel pytest ::: x", 2, None, id="lane-parallel-pytest"),
    pytest.param("lane", "parallel make test-one ::: DIR=x", 2, "make zone-test-one", id="lane-parallel-make"),
    pytest.param("lane", 'parallel "pytest x" ::: y', 2, "ccjin run -- parallel 'pytest x' ::: y", id="lane-parallel-quoted"),
    pytest.param("lane", "parallel -j 4 pytest ::: x", 2, None, id="lane-parallel-jobs"),
    pytest.param("lane", "parallel 'env pytest' ::: x", 2, None, id="lane-parallel-env"),
    pytest.param("lane", "parallel 'sh -c \"pytest x\"' ::: a", 2, None, id="lane-parallel-shell"),
    pytest.param("lane", "bun --cwd X test", 2, None, id="lane-bun-cwd"),
    pytest.param("lane", "cargo --manifest-path X test", 2, None, id="lane-cargo-manifest"),
    pytest.param("lane", "swift --package-path X test", 2, None, id="lane-swift-package"),
    pytest.param("lane", "cargo +nightly test", 2, None, id="lane-cargo-nightly"),
    pytest.param("lane", "go -C dir test", 2, None, id="lane-go-dir"),
    pytest.param("lane", "npm --prefix X test", 2, None, id="lane-npm-prefix"),
    pytest.param("lane", "uv run pytest x", 2, "ccjin run -- uv run pytest x", id="lane-uv"),
    pytest.param("lane", "uv run --with x pytest", 2, None, id="lane-uv-with"),
    pytest.param("lane", "poetry run pytest", 2, None, id="lane-poetry"),
    pytest.param("lane", "pipenv run pytest", 2, None, id="lane-pipenv"),
    pytest.param("lane", "pdm run pytest", 2, None, id="lane-pdm"),
    pytest.param("lane", "hatch run test", 2, None, id="lane-hatch-run"),
    pytest.param("lane", "hatch test", 2, None, id="lane-hatch-test"),
    pytest.param("lane", "tox", 2, None, id="lane-tox"),
    pytest.param("lane", "nox", 2, None, id="lane-nox"),
    pytest.param("lane", "python3 -m unittest", 2, None, id="lane-unittest"),
    pytest.param("lane", "py.test", 2, None, id="lane-py-test"),
    pytest.param("lane", "pnpm test", 2, None, id="lane-pnpm"),
    pytest.param("lane", "pnpm run test", 2, None, id="lane-pnpm-run"),
    pytest.param("lane", "pnpm --dir X test", 2, None, id="lane-pnpm-dir"),
    pytest.param("lane", "yarn test", 2, None, id="lane-yarn"),
    pytest.param("lane", "yarn run test", 2, None, id="lane-yarn-run"),
    pytest.param("lane", "yarn --cwd X test", 2, None, id="lane-yarn-cwd"),
    pytest.param("lane", "npm run test:unit", 2, None, id="lane-npm-unit"),
    pytest.param("staff", "parallel pytest ::: x", 2, None, id="staff-parallel-pytest"),
    pytest.param("staff", "parallel make test-one ::: DIR=x", 2, "make zone-test-one", id="staff-parallel-make"),
    pytest.param("staff", 'parallel "pytest x" ::: y', 2, "ccjin run -- parallel 'pytest x' ::: y", id="staff-parallel-quoted"),
    pytest.param("lane", "ccjin run -- uv run pytest x", 0, None, id="lane-ccjin-uv"),
    pytest.param("lane", "parallel echo ::: x", 0, None, id="lane-parallel-echo"),
    pytest.param("lane", "uv run python3 x.py", 0, None, id="lane-uv-python"),
    pytest.param("staff", "parallel echo ::: x", 0, None, id="staff-parallel-echo"),
    pytest.param("lane", "cd crates/cli && parallel npm ci ::: x", 0, None, id="lane-parallel-npm-ci"),
    pytest.param("staff", "cd crates/cli && parallel npm ci ::: x", 0, None, id="staff-parallel-npm-ci"),
    pytest.param("lane", "uv --color auto run pytest", 2, None, id="lane-uv-color"),
    pytest.param("lane", "uv run --color auto pytest", 2, None, id="lane-uv-run-color"),
    pytest.param("lane", "parallel --nice 10 pytest ::: x", 2, None, id="lane-parallel-nice"),
    pytest.param("lane", "npm --omit dev test", 2, None, id="lane-npm-omit"),
    pytest.param("lane", "npm run -w pkg test", 2, None, id="lane-npm-run-workspace"),
    pytest.param("lane", "npm run --prefix X test", 2, None, id="lane-npm-run-prefix"),
    pytest.param("lane", "cd crates/cli && npm_config_global=true parallel npm install x ::: y", 2, "global",
                 id="lane-parallel-npm-global-env"),
    pytest.param("staff", "cd crates/cli && npm_config_global=true parallel npm install x ::: y", 2, "global",
                 id="staff-parallel-npm-global-env"),
    pytest.param("lane", "uv run --cache-dir /tmp/c pytest x", 2, None, id="lane-uv-run-cache-dir"),
    pytest.param("lane", "uv --cache-dir X run pytest", 2, None, id="lane-uv-cache-dir"),
    pytest.param("lane", "npm --location global test", 2, None, id="lane-npm-location"),
    pytest.param("lane", "yarn workspace p test", 2, None, id="lane-yarn-workspace"),
    pytest.param("lane", "uv run python script.py", 0, None, id="lane-uv-run-python"),
    pytest.param("lane", "parallel ::: pytest x", 2, None, id="lane-parallel-commandless"),
    pytest.param("staff", "parallel ::: pytest x", 2, None, id="staff-parallel-commandless"),
    pytest.param("lane", "cat list | parallel", 2, "ccjin run -- parallel", id="lane-parallel-stdin"),
    pytest.param("staff", "parallel {} ::: pytest x", 2, None, id="staff-parallel-placeholder"),
    pytest.param("lane", "npm -- test", 2, None, id="lane-npm-dashdash"),
    pytest.param("lane", "npm -- run test", 2, None, id="lane-npm-dashdash-run"),
    pytest.param("lane", "bun -- test", 2, None, id="lane-bun-dashdash"),
    pytest.param("lane", "uv run timeout 300 pytest x", 2, None, id="lane-uv-timeout"),
    pytest.param("lane", "uv run env pytest x", 2, None, id="lane-uv-env"),
    pytest.param("lane", 'uv run sh -c "pytest x"', 2, "ccjin run -- uv run sh -c 'pytest x'", id="lane-uv-shell"),
    pytest.param("lane", "uv run parallel {} ::: pytest x", 0, None, id="lane-uv-parallel-placeholder"),
])
def test_pretool_tests_via_jin(tmp_path, session, command, exit_code, token):
    repo, env = team_env(tmp_path, session)
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if exit_code:
        assert len(result.stderr.splitlines()) == 1
        assert (token or f"ccjin run -- {command}") in result.stderr
    else:
        assert result.stderr == ""


@pytest.mark.parametrize("team,jin,expected,absent", [
    pytest.param("team-product", True, "ccjin run", None, id="product-jin"),
    pytest.param("team-product", False, "make zone-test-one", "ccjin run", id="product-no-jin"),
    pytest.param("team-moot", True, "ccjin run", None, id="moot-jin"),
    pytest.param("team-moot", False, "make zone-test-one", "ccjin run", id="moot-no-jin"),
])
def test_subagent_lane_notice(tmp_path, team, jin, expected, absent):
    _, env = team_env(tmp_path, "lane", team, jin)
    result = run_hook(HOOK, ["subagent"], input="{}", env=env)
    assert result.returncode == 0
    notice = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    assert expected in notice
    if absent:
        assert absent not in notice
