"""Type-check scope and cache behavior through the zone-tool check command."""
import json
import os
import shlex

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only",
)


@pytest.mark.parametrize("case,expected_codes,expected_runs", [
    pytest.param("changed-command", [0, 1], ["a|pk/A|unit", "b|pk/A|unit"], id="changed-command"),
    pytest.param("same-command", [0, 0], ["a|pk/A|unit"], id="same-command"),
    pytest.param("legacy", [1, 1], ["b|pk/A|unit", "b|pk/A|unit"], id="legacy-no-command"),
    pytest.param("scopes-and-tree", [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/B|unit", "a|pk/A|unit"], id="scopes-and-tree"),
    pytest.param("failed-check", [1, 1], ["b|pk/A|unit", "b|pk/A|unit"], id="failed-not-reused"),
    pytest.param("unit-to-integration", [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/A|integration"], id="unit-to-integration"),
    pytest.param("integration-to-unit", [0, 0],
                 ["a|pk/A|integration", "a|pk/A|unit"], id="integration-to-unit"),
])
def test_check_cache(cli_repo, tmp_path, case, expected_codes, expected_runs):
    repo, env, tool, _ = cli_repo
    log = tmp_path / "checks.log"
    scripts = {}
    for name, status in (("a", 0), ("b", 1)):
        script = tmp_path / name
        script.write_text(f"#!/bin/sh\nprintf '%s|%s|%s\\n' {name} \"$DIR\" \"${{GROUP:-unit}}\" >> {shlex.quote(str(log))}\n"
                          + ("echo 'warning: this looks wrong'\n" if status else "") + f"exit {status}\n")
        script.chmod(0o755)
        scripts[name] = shlex.quote(str(script))
    steps = {
        "changed-command": [("a", "pk/A", None), ("b", "pk/A", None)],
        "same-command": [("a", "pk/A", None)] * 2,
        "legacy": [("b", "pk/A", None)] * 2,
        "scopes-and-tree": [("a", d, None) for d in ("pk/A", "pk/B", "pk/A", "pk/B", "pk/A")],
        "failed-check": [("b", "pk/A", None)] * 2,
        "unit-to-integration": [("a", "pk/A", g) for g in (None, None, "integration", "integration", None)],
        "integration-to-unit": [("a", "pk/A", g) for g in ("integration", None)],
    }[case]
    codes = []
    for index, (name, directory, group) in enumerate(steps):
        if case == "scopes-and-tree" and index == 4:
            (repo / "pk/A/test_a.py").write_text("changed\n")
        if case == "legacy" and index == 1:
            guards = repo / ".git/codeteam-test-guards.json"
            state = json.loads(guards.read_text())
            state["checks"]["pk/A"]["ok"] = True
            del state["checks"]["pk/A"]["cmd"]
            guards.write_text(json.dumps(state))
        env["ZONE_CHECK_CMD"] = scripts[name]
        if group is None:
            env.pop("GROUP", None)
        else:
            env["GROUP"] = group
        result = tool("check", directory)
        codes.append(result.returncode)
        assert ("zone-check: clean" if name == "a" else "zone-check: FAILS") in result.stdout
        if name == "b":
            assert "warning: this looks wrong" in result.stdout
    assert codes == expected_codes
    assert log.read_text().splitlines() == expected_runs
    if case == "scopes-and-tree":
        # The check on the changed tree drops every other scope's cached result: only pk/A's is kept.
        assert set(json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]) == {"pk/A"}


@pytest.mark.parametrize("zone,args,expected", [
    pytest.param("Packages/VaultKit/", [], "Packages/VaultKit", id="lane-zone"),
    pytest.param(".", [], ".", id="root-zone"),
    pytest.param("", [], ".", id="empty-zone"),
    pytest.param("Packages/VaultKit", [""], "Packages/VaultKit", id="empty-argument"),
    pytest.param(None, [], ".", id="no-zone"),
    pytest.param("Packages/VaultKit", ["Packages/Other"], "Packages/Other", id="explicit-dir"),
])
def test_check_default_dir(cli_repo, tmp_path, zone, args, expected):
    _, env, tool, _ = cli_repo
    log = tmp_path / "dir.log"
    env["ZONE_CHECK_CMD"] = f"printf '%s\\n' \"$DIR\" > {shlex.quote(str(log))}; :"
    if zone is not None:
        env["CODETEAM_ZONE"] = zone
    result = tool("check", *args)
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean" in result.stdout
    assert log.read_text().strip() == expected


def test_check_shows_quoted_path(cli_repo):
    _, env, tool, _ = cli_repo
    env["ZONE_CHECK_CMD"] = "true"
    result = tool("check", "pkg space")
    assert result.returncode == 0, result.stderr
    assert "true 'pkg space'" in result.stdout
