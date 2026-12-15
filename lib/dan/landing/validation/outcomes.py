from __future__ import annotations

import re
import shlex

from dan.failures.failing_test_names import failing_test_names
from dan.failures.failure_lines import FAILURE_LINES, failure_lines
from dan.failures.vitest_failures import file_test_rows
from dan.landing.review.findings import all_findings
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.review.findings import validation_log

from .tier import ssh


def validation_tests(res: dict, steps_log: str | None, open_names: list[str]) -> list[dict]:
    suite = suite_row(res)
    if steps_log is not None:
        tests = [{"name": match[2], "result": match[1].lower(), "seconds": float(match[3])}
                 for line in steps_log.splitlines()
                 if (match := re.fullmatch(r"(PASS|FAIL|HUNG) (.+) \((\d+) s\)", line))]
        if res["result"] in ("fail", "hung") and not any(test["result"] == res["result"] for test in tests):
            tests.append(suite)
        return tests
    return team_validation_tests(res, open_names)


def team_validation_tests(res: dict, open_names: list[str]) -> list[dict]:
    """A team's suite names failing zones or modules, or else failing test files (vitest's summary); a pass also clears
    its open test names."""
    suite = suite_row(res)
    if res["result"] == "pass":
        return [suite, *({"name": name, "result": "pass", "seconds": None} for name in open_names)]
    failed = re.findall(r"(?:^|[|\n])\s*FAILED (?:ZONES|MODULES):([^|\n]*)", res.get("tail", ""))
    if res["result"] in ("fail", "hung") and failed:
        names = list(dict.fromkeys(failed[-1].split()))
        tests = [{"name": name, "result": "fail", "seconds": None} for name in names]
        tests.extend({"name": name, "result": "pass", "seconds": None} for name in open_names if name not in names)
        if res["result"] == "hung":
            tests.append(suite)
        return tests
    return file_test_rows(res, open_names) or [suite]


def suite_row(res):
    return {"name": "suite", "result": res["result"], "seconds": res.get("seconds")}


def remote_failure_lines(ports: LandingPorts, a: dict, C: str) -> str:
    """The failure lines of the validation machine's whole log for C, chosen there by grep with FAILURE_LINES: the
    result keeps only the log's tail, which may hold none of them (moot, 2026-11-11: two Rust failures were recorded
    as 'suite'). A local run reads its own log through failure_lines."""
    try:
        r = ssh(ports, a, f"grep -hE {shlex.quote(FAILURE_LINES)} ~/land-check-logs/{C}.log 2>/dev/null | tail -400",
                timeout=120)
    except (OSError, ProcessError):
        return ""
    return r.stdout if r.returncode in (0, 1) else ""


def kept_failure_lines(ports: LandingPorts, a: dict, C: str) -> str:
    """The failure lines of the kept log of tier a's run at C: read here for a local tier, on the validation machine
    for a remote one; "" when the log is missing."""
    if not a.get("local"):
        return remote_failure_lines(ports, a, C)
    log = ports.home / "land-check-logs" / f"{C}.log"
    return failure_lines(ports.files.read_text(log, errors="replace")) if ports.files.exists(log) else ""


def mark_failed_rows(tests: list[dict], failing: list[str], log: str) -> None:
    """Every fail or hung row names the kept log, and the run's failing tests when it names none of its own."""
    for test in tests:
        if test["result"] in ("fail", "hung"):
            test["log"] = log
            if failing:
                test.setdefault("failing", failing)


def validation_test_rows(ports: LandingPorts, team: Team, a: dict, C: str, res: dict) -> list[dict]:
    if res["result"] not in ("pass", "fail", "hung"):
        return []
    steps_log = None
    if a.get("local") and a.get("steps"):
        log = ports.home / "land-check-logs" / f"{C}.log"
        steps_log = ports.files.read_text(log) if ports.files.exists(log) else ""
    failing = []
    if steps_log is None and res["result"] in ("fail", "hung"):
        lines = kept_failure_lines(ports, a, C)
        res = dict(res, tail=res.get("tail", "") + "\n" + lines)
        failing = failing_test_names(lines)[:20]
    tests = validation_tests(res, steps_log,
                             list(dict.fromkeys(fix["test"] for fix in all_findings(team, ports=ports)
                                                if fix["state"] == "open" and fix.get("by") == "validation")))
    mark_failed_rows(tests, failing, validation_log(a, C))
    return tests
