# codechi:test zit
"""Group selection at the check command boundary, with the checker's actual invocation recorded."""
import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_check import cmd_check


@pytest.fixture
def checks(checkout):
    p = checkout.ports
    log = []

    def checker(call):
        if call.argv[0] == "make":
            if "-n" in call.argv:
                return 0, Result(0, checkout.read("Makefile").encode())
            assert call.argv == ("make", "--no-print-directory", "check")
        else:
            assert call.argv == ("sh", "-c", 'a "$@"', "zone-check", "pk/A")
        log.append("|".join(["a", call.env["DIR"], call.env.get("GROUP", "unset")]))
        return 0, Result(0)

    p.proc.programs.update(sh=checker, make=checker)
    return log


@pytest.mark.parametrize("extra_env,steps,expected_runs", [
    pytest.param({}, ["make"], ["a|pk/A|unset"], id="no-group"),
    pytest.param({"GROUP": "integration"}, ["make"], ["a|pk/A|unset"], id="environment-group"),
    pytest.param({env_name("CODETEAM_TEST_GROUP"): "integration"}, ["make"], ["a|pk/A|unset"], id="environment-test-group"),
    pytest.param({}, ["make-group"], ["a|pk/A|integration"], id="command-line-group"),
    pytest.param({}, ["make", "direct", "make"], ["a|pk/A|unset", "a|pk/A|unit"], id="make-direct-make"),
    pytest.param({}, ["direct", "make"], ["a|pk/A|unit", "a|pk/A|unset"], id="direct-make"),
    pytest.param({"ZONE_CHECK_ALL_GROUPS": "1"}, ["direct"], ["a|pk/A|unit"],
                 id="direct-ignores-environment-word"),
])
def test_make_check_group_scope(checkout, checks, extra_env, steps, expected_runs):
    checkout.ports.env.update(ZONE_CHECK_CMD="a", **extra_env)
    for step in steps:
        args = ["--all-groups"] if step == "make" else []
        group = "integration" if step == "make-group" else None
        result = checkout.run(cmd_check, *args, "pk/A", group=group)
        assert result.returncode == 0, result.stdout + result.stderr
    assert checks == expected_runs


@pytest.mark.parametrize("blind,command,expected_runs", [
    pytest.param("1", True, ["a|pk/A|unset"], id="blind-command"),
    pytest.param(None, True, ["a|pk/A|unset", "a|pk/A|unit", "a|pk/A|integration"], id="default-command"),
    pytest.param("1", False, ["a|pk/A|unset", "a|pk/A|unit", "a|pk/A|integration"], id="blind-make-fallback"),
])
def test_check_group_blind(checkout, checks, blind, command, expected_runs):
    env = checkout.ports.env
    if blind is not None:
        env["ZONE_CHECK_GROUP_BLIND"] = blind
    if command:
        env["ZONE_CHECK_CMD"] = "a"
    else:
        checkout.write("Makefile", "check:\n\ta\n")
        checkout.git.stage(checkout.repo)
        checkout.git.commit(checkout.repo, "add check")
    for group, args in [(None, ["--all-groups"]), (None, []), ("integration", [])]:
        if group:
            env[env_name("CODETEAM_TEST_GROUP")] = group
        result = checkout.run(cmd_check, *args, "pk/A")
        assert result.returncode == 0, result.stdout + result.stderr
    assert checks == expected_runs
