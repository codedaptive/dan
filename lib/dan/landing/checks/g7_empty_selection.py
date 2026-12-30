from __future__ import annotations

import re
from pathlib import Path

from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.landing.outcomes import SUMMARY_LINE
from dan.landing.queue.followups import step_owner
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_NO_TESTS_LINE = re.compile(r"^test-one: (.+): no tests$", re.M)


def g7_empty_selection(ports: LandingPorts, team: Team, folder: Path, result: dict) -> None:
    """Fail a passed step whose only verdict is NO TESTS when its zone holds a test file of the kind
    the step ran in folder: a RIT file for a "rits" step, else an integration test file."""
    if result["outcome"] != "PASS":
        return
    text = result["text"]
    verdicts = {summary["verdict"] for summary in SUMMARY_LINE.finditer(text)}
    if verdicts - {"NO TESTS"} or not (verdicts or _NO_TESTS_LINE.search(text)):
        return
    selector = team.c("rit_selector", None) if result["name"].startswith("rits ") else None
    cause = selected_nothing_cause(ports, team, folder, step_owner(team, result["name"], ports=ports), selector)
    if cause is None:
        return
    reason = f"{result['name']}: selected no tests (NO TESTS): a step that runs no test is no pass: {cause}"
    result["outcome"] = "FAIL"
    result["tail"] = [*result["tail"], reason]
    result["text"] = "\n".join([*text.splitlines(), reason, ""])
