"""cmd_tool_check: the tool-check command, tool_check at the git top of the current folder."""

from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.holds_rule_error import holds_rule_error
from dan.landing.checks.record import record_tool_check
from dan.landing.checks.report_layout_failure import report_layout_failure
from dan.landing.checks.request_layout import request_layout_refusals
from dan.landing.checks.tools import (
    cctao_check_run,
    check_command_run,
    print_tool_findings,
    report_at_top,
)
from dan.landing.findings.tools import record_tool_findings
from dan.landing.folders.roots import missing_root_files
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.landing_review import TextResult
from dan.ports.team import LandingTeam as Team


def cmd_tool_check(ports: LandingPorts, team: Team, a: object) -> None:
    """Run tool_check at the git top of the current folder on a.paths, its findings and result recorded under a.wo's
    key (tool_check_key), and exit through sys.exit with its exit. When git rev-parse fails the check could not run:
    the last line is "tool-check: REFUSED: the check could not run: <why>" and the exit is 2."""
    try:
        git = ports.run_tool(["git", "rev-parse", "--show-toplevel"])
        why = f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}" if git.returncode else ""
    except OSError as e:
        why = f"git rev-parse: {e}"
    if why:
        ports.output(f"tool-check: REFUSED: the check could not run: {why}")
        raise SystemExit(COULD_NOT_RUN)
    raise SystemExit(tool_check(ports, team, Path(git.stdout.strip()), a.wo, a.paths))


# cctao's exit codes (Tao's caller contract, S-15; SPEC-baseline's precedence 1, 5, 3, 4, 6, 0): 0 clean or
# warnings only, 1 a quality error, 4 security errors only, 6 a repository rule whose paths match no file (listed in
# the report's covers_nothing). 6 passes like 4: it is a fault in the rule file, not in the work order's code. Every
# other code (2 setup, 3 a rule not available, 5 an engine failed, a signal) means the check did not run whole, so it
# is never clean. tool-check returns ENGINE_FAILED on cctao's 5 and COULD_NOT_RUN on every other cause.
CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING = 0, 1, 4, 6
# The default of [land] check_rules: the rule file cctao_check_run passes to cctao as --rules, relative to the repository
# top (a check_rules starting with ~ is expanded to this machine's home), and named on each covers_nothing line and in
# the findings record, whichever check runs.
RULES_FILE = "tao.toml"
PASS, REFUSE, COULD_NOT_RUN = 0, 1, 2
# cctao's 5 passed through as tool-check's exit, so a caller can tell an engine that failed (5) from a check that
# could not run (COULD_NOT_RUN, 2).
ENGINE_FAILED = 5
TAIL = 12


class _CouldNotRun(Exception):
    """The check could not run: why, cctao's stderr and stdout to show the tail of, and the exit code."""

    def __init__(self, why: str, stderr: str = "", stdout: str = "", code: int = COULD_NOT_RUN):
        super().__init__(why)
        self.why, self.stderr, self.stdout, self.code = why, stderr, stdout, code


def tool_check(ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str]) -> int:
    """Run cctao check at top on paths (cctao_check_run), with [land] check_rules (RULES_FILE by default) as the rule
    file and tool_check_base's commit as the base, and return the exit: 0 for a valid run with exit 0, 1, 4 or 6,
    5 when cctao exits 5, 2 when the check could not run for any other cause. Everything goes to stdout. When [land]
    check_command is set, its argv with {base} replaced by that commit runs at the top in place of cctao
    (check_command_run), with no paths; its exit codes, report and stderr are read as cctao's below ("cctao" then means
    whichever ran), and check_rules is still the rule file named.

    Exit 0 prints "tool-check: clean". On exit 1, 4 or 6 under cctao each finding's path is made relative to the
    repository top (report_at_top: cctao gives it relative to the rule file's folder); check_command's paths are taken as
    already relative to the top. The report is recorded with record_tool_findings under tool_check_key(team, top, wo),
    at the rule file; then each severity-"error" finding is printed in report order as
    `<path>:<line> Reason: <rule> <what> (<kind>)`, or `<path> Reason: ...` when its line is null; then each
    covers_nothing entry as `<rule file> Reason: <rule> covers nothing (rule-file)`; then a last line naming the IDs:
    "tool-check: passes with security findings only" on 4, "tool-check: passes with rules that cover nothing" on 6,
    "tool-check: passes; rule findings warn" on 1. The check could not run when tool_check_base, cctao_check_run or
    check_command_run raises RuntimeError, cctao exits with any other code, its stdout is not a JSON object whose
    int (not bool) "exit" equals its exit code, an exit 0 report holds any severity-"error" finding, an exit 4 or 6
    report holds a severity-"error" finding whose kind is not "security", an exit 1 report holds no such finding,
    an exit 6 report lacks a non-empty covers_nothing list, or the key or the recorder raises an Exception:
    then, after the last 12 lines of cctao's stdout and then of its stderr when cctao
    ran, the last line is "tool-check: REFUSED: the check could not run: <why>", and the exit is 5 when cctao exited 5,
    else 2. No findings are recorded when cctao's exit code or report is wrong.

    First the root files top lacks (missing_root_files) print as "tool-check: <top> lacks <files> that the repo has";
    then, under cctao, a missing rule file means the check could not run: "<rules> missing at the repository top".
    Whatever the exit, record_tool_check then records it for the request folder's join (G1)."""
    try:
        code = _check(ports, team, top, wo, paths)
    except _CouldNotRun as e:
        for line in e.stdout.splitlines()[-TAIL:] + e.stderr.splitlines()[-TAIL:]:
            ports.output(f"  {line}")
        ports.output(f"tool-check: REFUSED: the check could not run: {e.why}")
        code = e.code
    record_tool_check(ports, team, top, wo, paths, code)
    return code


def _check(ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str]) -> int:
    """Refuse new files outside the layout before running the configured check."""
    rules = ports.files.expanduser(team.c("check_rules", RULES_FILE))
    command = team.c("check_command", None)
    lacks = missing_root_files(ports, team, top)
    if lacks:
        ports.output(f"tool-check: {top} lacks {', '.join(lacks)} that the repo has")
    try:
        base = tool_check_base(ports, team, top)
        if lines := request_layout_refusals(ports, team, top, wo, base):
            report_layout_failure(ports.output, "tool-check", lines)
            return REFUSE
        if command is None and not ports.files.exists(top / rules):
            raise _CouldNotRun(f"{rules} missing at the repository top")
        r = (
            cctao_check_run(ports, top, paths, rules, base)
            if command is None
            else check_command_run(ports, top, command, base)
        )
    except (RuntimeError, GitError) as e:
        raise _CouldNotRun(str(e)) from e
    report = _report(r)
    if r.returncode == CLEAN:
        ports.output("tool-check: clean")
        return PASS
    report, stdout = report_at_top(report, r.stdout, rules) if command is None else (report, r.stdout)
    return _record(ports, team, top, wo, r, report, stdout, rules)


def _check_findings(report: dict, r: TextResult) -> None:
    """Raise _CouldNotRun when the findings contradict cctao's exit."""
    if r.returncode == CLEAN:
        findings = report.get("findings")
        if isinstance(findings, list) and any(isinstance(f, dict) and f.get("severity") == "error" for f in findings):
            raise _CouldNotRun("cctao exited 0 but its report holds an error finding", r.stderr, r.stdout)
        return
    if r.returncode == COVERS_NOTHING:
        covers_nothing = report.get("covers_nothing")
        if not (isinstance(covers_nothing, list) and covers_nothing):
            raise _CouldNotRun("cctao exited 6 but its report lists no rule in covers_nothing", r.stderr, r.stdout)
    quality_error = holds_rule_error(report)
    if r.returncode == QUALITY and not quality_error:
        raise _CouldNotRun("cctao exited 1 but its report holds no quality error", r.stderr, r.stdout)
    if r.returncode in (SECURITY_ONLY, COVERS_NOTHING) and quality_error:
        raise _CouldNotRun(f"cctao exited {r.returncode} but its report holds a quality error", r.stderr, r.stdout)


def _record(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, report: dict, stdout: str, rules: str
) -> int:
    """Return PASS after recording and printing findings for cctao exits 1, 4 and 6."""
    try:
        ids = record_tool_findings(ports, team, stdout, tool_check_key(ports, team, top, wo), rules=rules)
    except Exception as e:
        raise _CouldNotRun(f"recording the findings failed: {e}", r.stderr, r.stdout) from e
    print_tool_findings(ports, report, rules)
    recorded = ", ".join(ids) or "none new"
    if r.returncode == SECURITY_ONLY:
        ports.output(f"tool-check: passes with security findings only (recorded: {recorded})")
    elif r.returncode == COVERS_NOTHING:
        ports.output(f"tool-check: passes with rules that cover nothing (recorded: {recorded})")
    else:
        ports.output(f"tool-check: passes; rule findings warn (recorded: {recorded})")
    return PASS


def _report(r: TextResult) -> dict:
    if r.returncode not in (CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING):
        raise _CouldNotRun(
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
        raise _CouldNotRun(f"cctao's report is not a JSON object with exit {r.returncode}", r.stderr, r.stdout)
    _check_findings(report, r)
    return report


def _exit_matches(value: object, code: int) -> bool:
    """value is an int equal to code; a bool is not an int here, since JSON true is not an exit code."""
    return isinstance(value, int) and not isinstance(value, bool) and value == code
