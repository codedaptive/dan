# codechi:test zit
import pytest
from dan.landing.checks.slots import check_slot_steps
from dan.model.process import Result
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
    team.zones = {"app": ["app"]}
    team.m["env"]["ZONE_CHECK_CMD"] = command
    team.m["land"]["check"] = "ignored"

    def make(invocation):
        assert invocation.argv == ("make", "-n", "--no-print-directory", "check")
        return 0, Result(0) if target else Result(2, stderr=b"No rule to make target 'check'")

    ports.proc.programs["make"] = make
    result = check_slot_steps(ports, team, team.repo, ["app"])
    assert result == (
        None
        if expected is None
        else [("compile app (app)", f"ZONE_CHECK=1 ZONE_CHECK_CMD='{expected}' /bin/zone-tool check app")]
    )
