"""Type-check scope and cache behavior through the zone-tool check command."""
import json

import pytest


@pytest.mark.parametrize("steps,expected_codes,expected_runs", [
    pytest.param([("a", "pk/A", None), ("b", "pk/A", None)], [0, 1], ["a|pk/A|unit", "b|pk/A|unit"],
                 id="changed-command"),
    pytest.param([("a", "pk/A", None)] * 2, [0, 0], ["a|pk/A|unit"], id="same-command"),
    pytest.param([("b", "pk/A", None), ("legacy", "pk/A", None)], [1, 1], ["b|pk/A|unit", "b|pk/A|unit"],
                 id="legacy-no-command"),
    pytest.param([("a", d, None) for d in ("pk/A", "pk/B", "pk/A", "pk/B", "edit")], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/B|unit", "a|pk/A|unit"], id="scopes-and-tree"),
    pytest.param([("b", "pk/A", None)] * 2, [1, 1], ["b|pk/A|unit", "b|pk/A|unit"], id="failed-not-reused"),
    pytest.param([("a", "pk/A", g) for g in (None, None, "integration", "integration", None)], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/A|integration"], id="unit-to-integration"),
    pytest.param([("a", "pk/A", g) for g in ("integration", None)], [0, 0],
                 ["a|pk/A|integration", "a|pk/A|unit"], id="integration-to-unit"),
])
def test_check_cache(cli_repo, tmp_path, steps, expected_codes, expected_runs):
    """Each step: (check script, DIR, GROUP); a GROUP of None sets none, so the check gets the
    run's group (unit). "legacy" reruns b after its saved result is rewritten as a clean one
    with no command (a guard file from before commands were kept); DIR "edit" changes pk/A/test_a.py and checks pk/A."""
    repo, env, tool, _ = cli_repo
    log = tmp_path / "checks.log"
    for name, status in (("a", 0), ("b", 1)):
        (tmp_path / name).write_text(f"#!/bin/sh\nprintf '%s|%s|%s\\n' {name} \"$DIR\" \"${{GROUP-unset}}\" >> '{log}'\n"
                                     f"exit {status}\n")
        (tmp_path / name).chmod(0o755)
    codes = []
    for name, directory, group in steps:
        if name == "legacy":
            guards = repo / ".git/codeteam-test-guards.json"
            state = json.loads(guards.read_text())
            state["checks"]["pk/A"]["ok"] = True
            del state["checks"]["pk/A"]["cmd"]
            guards.write_text(json.dumps(state))
            name = "b"
        if directory == "edit":
            (repo / "pk/A/test_a.py").write_text("changed\n")
            directory = "pk/A"
        env["ZONE_CHECK_CMD"] = str(tmp_path / name)
        result = tool("check", directory, group=group)
        codes.append(result.returncode)
        assert ("zone-check: clean" if name == "a" else "zone-check: FAILS") in result.stdout
    assert codes == expected_codes
    assert log.read_text().splitlines() == expected_runs
    if ("a", "edit", None) in steps:
        # The check on the changed tree drops every other scope's cached result: only pk/A's is kept.
        assert set(json.loads((repo / ".git/codeteam-test-guards.json").read_text())["checks"]) == {"pk/A"}


def test_check_shows_quoted_path(cli_repo):
    _, env, tool, _ = cli_repo
    env["ZONE_CHECK_CMD"] = "true"
    result = tool("check", "pkg space")
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean (true 'pkg space')" in result.stdout.splitlines()
