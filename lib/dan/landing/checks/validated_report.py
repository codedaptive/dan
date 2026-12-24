from __future__ import annotations

import json

from dan.landing.checks.could_not_run import COULD_NOT_RUN, ENGINE_FAILED, CouldNotRun
from dan.ports.landing_review import TextResult

CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING = 0, 1, 4, 6


def validated_report(r: TextResult) -> dict:
    """The JSON report of a check run that exited 0, 1, 4 or 6. Raises CouldNotRun when it exited with any other code
    (with code 5 when it exited 5), its stdout is not a JSON object whose int (not bool) "exit" equals its exit code
    (the why ends "(tool fault)"), an exit 6 report has no non-empty covers_nothing list or holds a severity-"error"
    finding whose kind is not "security", or an exit 1 report holds no such finding."""
    if r.returncode not in (CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING):
        raise CouldNotRun(
            f"cctao exited {r.returncode}",
            r.stderr,
            r.stdout,
            ENGINE_FAILED if r.returncode == ENGINE_FAILED else COULD_NOT_RUN,
        )
    try:
        report = json.loads(r.stdout)
    except ValueError:
        report = None
    if not isinstance(report, dict) or not _exit_matches(report.get("exit"), r.returncode):
        raise CouldNotRun(
            f"cctao's report is not a JSON object with exit {r.returncode} (tool fault)", r.stderr, r.stdout
        )
    if r.returncode == COVERS_NOTHING:
        _check_covers_nothing(report, r)
    if r.returncode == QUALITY and not _holds_rule_error(report):
        raise CouldNotRun("cctao exited 1 but its report holds no quality error", r.stderr, r.stdout)
    return report


def _check_covers_nothing(report: dict, r: TextResult) -> None:
    """Raise CouldNotRun when an exit 6 report lists no rule in covers_nothing or holds a quality error."""
    covers_nothing = report.get("covers_nothing")
    if not (isinstance(covers_nothing, list) and covers_nothing):
        raise CouldNotRun("cctao exited 6 but its report lists no rule in covers_nothing", r.stderr, r.stdout)
    if _holds_rule_error(report):
        raise CouldNotRun("cctao exited 6 but its report holds a quality error", r.stderr, r.stdout)


def _holds_rule_error(report: dict) -> bool:
    """Whether report's findings list holds a severity-"error" finding whose kind is not "security"."""
    findings = report.get("findings")
    return isinstance(findings, list) and any(
        isinstance(f, dict) and f.get("severity") == "error" and f.get("kind") != "security" for f in findings
    )


def _exit_matches(value: object, code: int) -> bool:
    """value is an int equal to code; a bool is not an int here, since JSON true is not an exit code."""
    return isinstance(value, int) and not isinstance(value, bool) and value == code
