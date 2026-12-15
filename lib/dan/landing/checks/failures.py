from __future__ import annotations

import shlex
from pathlib import Path

import dan.landing.checks.receipts as checks_receipts
from dan.failures.integration import step_failed
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import team_env
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def failing_entries(entries: list[dict], run: list[dict]) -> list[dict]:
    """The entries ({"step", "check", "tests"}, as g7_test_failures gives them) that fail in run, a run's failure
    entries: an entry with tests when each of its tests fails in run under the same step; one with no tests by its
    check when it has one (run holds that check under the same step), else by its step (run holds any failure of that
    step). A step run fails whole (check None, tests []) names no test, so it fails no entry that names tests."""
    failed = (
        {(r["step"], "step") for r in run}
        | {(r["step"], "check", r["check"]) for r in run}
        | {(r["step"], "test", test) for r in run for test in r["tests"]}
    )
    return [entry for entry in entries if failed.issuperset(_keys(entry))]


def _keys(entry: dict) -> set[tuple]:
    if entry["tests"]:
        return {(entry["step"], "test", test) for test in entry["tests"]}
    if entry["check"] is not None:
        return {(entry["step"], "check", entry["check"])}
    return {(entry["step"], "step")}


def rerun_g7_steps(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    """Run in folder, one after another (step_results with concurrent=False, the integration group's team_env), each
    distinct step among entries, in the entries' order: a ccjin step (its command in rec["g7"] holds `<ccjin> run`) as
    `<ccjin> run --level integration <the entries' check ids>`, or as recorded when an entry of that step has check
    None (the whole step failed); any other step as recorded in rec["g7"]. Before they run, fresh_failed_receipts
    runs fresh the ccjin checks whose receipts record failed, broken, or flaky where it does not count, so no such
    receipt answers them (none runs fresh where `ccjin status` cannot be read); after, rerun_flaky runs once more,
    fresh, the flaky checks of each failed ccjin step, which then passes when they are all proven (SPEC v5.5 §8 step 3, ccjin rules 1 and 2). One line per step names its
    outcome. Returns the failure entries those runs give: for each failed step, g7_test_failures on the command
    run."""
    recorded = {step["step"]: step["command"] for step in rec["g7"]}
    steps = [
        (name, _command(recorded[name], [entry["check"] for entry in entries if entry["step"] == name]))
        for name in dict.fromkeys(entry["step"] for entry in entries)
    ]
    checks_receipts.fresh_failed_receipts(ports, team, folder, steps)
    results = checks_receipts.rerun_flaky(
        ports,
        team,
        folder,
        steps,
        step_results(ports, folder, steps, team_env(ports, team, "integration"), concurrent=False),
    )
    for (name, _), result in zip(steps, results):
        ports.emit(f"G7 rerun in {folder}: {name}: {result['outcome']}")
    return [
        entry
        for (name, command), result in zip(steps, results)
        if step_failed(result["outcome"])
        for entry in checks_receipts.g7_test_failures(ports, team, folder, name, command)
    ]


def _command(recorded: str, checks: list[str | None]) -> str:
    """A ccjin step narrowed to the checks, or the recorded command when it is no ccjin step or a check is None."""
    status = checks_receipts.status_words(recorded)
    ccjin = status[0] if status else None
    if ccjin is None or None in checks:
        return recorded
    return " ".join(shlex.quote(word) for word in (ccjin, "run", "--level", "integration", *dict.fromkeys(checks)))
