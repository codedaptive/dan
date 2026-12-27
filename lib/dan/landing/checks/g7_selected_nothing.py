from __future__ import annotations

from pathlib import Path

from dan.landing.checks.g7_no_step import NO_STEP
from dan.landing.checks.selected_nothing import selected_nothing
from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.queue.followups import step_owner
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def g7_selected_nothing(ports: LandingPorts, team: Team, folder: Path, result: dict) -> None:
    name, text = result["name"], result["text"]
    if name.endswith(NO_STEP) and result["outcome"] == "FAIL":
        result["selected_nothing"] = True
        return
    if result["outcome"] != "PASS" or not selected_nothing(text):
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
