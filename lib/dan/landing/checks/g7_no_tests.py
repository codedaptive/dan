from __future__ import annotations

import re
from pathlib import Path

from dan.landing.checks.g7_no_step import NO_STEP
from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.landing.outcomes import ZONE_TEST_SUMMARY
from dan.landing.queue.followups import step_owner
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_NO_TESTS_LINE = re.compile(r"^test-one: .+: no tests$", re.M)


def g7_no_tests(ports: LandingPorts, team: Team, folder: Path, result: dict) -> None:
    name, text = result["name"], result["text"]
    if name.endswith(NO_STEP) and result["outcome"] == "FAIL":
        result["selected_nothing"] = True
        return
    if result["outcome"] != "PASS":
        return
    verdicts = {verdict for verdict, _ in ZONE_TEST_SUMMARY.findall(text)}
    if verdicts - {"NO TESTS"} or not (verdicts or _NO_TESTS_LINE.search(text)):
        return
    selector = team.c("rit_selector", None) if name.startswith("rits ") else None
    cause = selected_nothing_cause(ports, team, folder, step_owner(team, name, ports=ports), selector)
    if cause is None:
        return
    reason = f"{name}: selected no tests (NO TESTS): a step that runs no test is no pass: {cause}"
    result.pop("verdict", None)
    result["outcome"] = "FAIL"
    result["selected_nothing"] = True
    result["tail"] = [*result["tail"], reason]
    result["text"] = "\n".join([*text.splitlines(), reason, ""])
