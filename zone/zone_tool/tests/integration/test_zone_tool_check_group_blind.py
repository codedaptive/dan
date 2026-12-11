"""With ZONE_CHECK_GROUP_BLIND=1 and ZONE_CHECK_CMD set, one clean check answers the all-groups, unit and integration
runs of a DIR; without the flag, or with the flag but no ZONE_CHECK_CMD (`make check`), each group runs the check."""
import subprocess

import pytest


@pytest.mark.parametrize("blind,command,expected_runs", [
    pytest.param("1", True, ["a|pk/A|unset"], id="blind-command"),
    pytest.param(None, True, ["a|pk/A|unset", "a|pk/A|unit", "a|pk/A|integration"], id="default-command"),
    pytest.param("1", False, ["a|pk/A|unset", "a|pk/A|unit", "a|pk/A|integration"], id="blind-make-fallback"),
])
def test_check_group_blind(cli_repo, tmp_path, root, blind, command, expected_runs):
    repo, env, tool, git = cli_repo
    log = tmp_path / "checks.log"
    script = tmp_path / "a"
    script.write_text(f"#!/bin/sh\nprintf 'a|%s|%s\\n' \"$DIR\" \"${{GROUP-unset}}\" >> '{log}'\n")
    script.chmod(0o755)
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"))
    if blind is not None:
        env["ZONE_CHECK_GROUP_BLIND"] = blind
    if command:
        env["ZONE_CHECK_CMD"] = str(script)
    else:
        (repo / "Makefile").write_text(f"check:\n\t@printf 'a|%s|%s\\n' \"$$DIR\" \"$${{GROUP-unset}}\" >> '{log}'\n")
        git("add", "Makefile")
        git("commit", "-qm", "add check")
    result = subprocess.run(["make", "--no-print-directory", "zone-check", "DIR=pk/A"], cwd=repo, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    result = tool("check", "pk/A")
    assert result.returncode == 0, result.stdout + result.stderr
    env["CODETEAM_TEST_GROUP"] = "integration"
    result = tool("check", "pk/A")
    assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == expected_runs
