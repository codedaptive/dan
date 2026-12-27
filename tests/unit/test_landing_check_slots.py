# codechi:test zit
import shlex
from contextlib import nullcontext

import pytest
from dan.landing.checks.slots import check_slot_command, g7_check_step
from dan.landing.main.cli import main, parser
from dan.model.process import Result
from dan.program.landing_commands import commands
from landing_cases import case  # noqa: F401


@pytest.mark.parametrize(
    "target, command, expected",
    [
        (False, "", None),
        (True, "", ""),
        (False, "{root}/run {home}/tool", "/team/run /team/team/tool"),
    ],
)
def test_check_slot_expands_only_configured_command(case, target, command, expected):
    ports, team = case
    team.m["env"]["ZONE_CHECK_CMD"] = command
    team.m["land"]["check"] = "ignored"

    def make(invocation):
        assert invocation.argv == ("make", "-n", "--no-print-directory", "check")
        return 0, Result(0) if target else Result(2, stderr=b"No rule to make target 'check'")

    ports.proc.programs["make"] = make
    assert check_slot_command(ports, team, team.repo) == expected


def test_g7_check_step_uses_combined_tests_check(case):
    ports, team = case
    team.m["env"]["ZONE_CHECK_CMD"] = "check team"
    team.zones = {"app": ["lib"]}
    ports.proc.programs["make"] = lambda invocation: (0, Result(0))

    steps = g7_check_step(ports, team, team.repo, ["app"])

    assert steps is not None and len(steps) == 1
    words = shlex.split(steps[0][1])
    assert words[2:] == [str(ports.here / "codeteam-land"), str(team.manifest), "combined-tests-check", "app=lib"]
    assert parser().parse_args(words[3:]).cmd == "combined-tests-check"


@pytest.mark.parametrize("argv,check_code,check_output,exit_code,expected", [
    pytest.param(["combined-tests-check", "app=lib"], 0, "check passed\n", 0,
                 "check passed", id="check-passes"),
    pytest.param(["combined-tests-check", "app=lib"], 1, "lib/x.py:3: error: broken\n", 1,
                 "combined integration check: fails in lib (app)", id="check-fails"),
    pytest.param(["combined-tests-run"], 0, "", 5,
                 "combined-tests-run: no landing waits for a verdict", id="run-no-landing"),
])
def test_combined_tests_dispatch(case, capsys, argv, check_code, check_output, exit_code, expected):
    ports, team = case
    ports.env["ZONE_CHECK_CMD"] = "team-check"
    ports.proc.programs["sh"] = lambda invocation: (0, Result(check_code, check_output.encode()))
    ports.manifest_scope = nullcontext
    ports.dispatch = lambda: (lambda manifest, create: team, commands(ports))

    with pytest.raises(SystemExit) as stop:
        main(lambda: ports, [str(team.manifest), *argv])

    assert stop.value.code == exit_code
    captured = capsys.readouterr()
    assert expected in captured.out + captured.err
