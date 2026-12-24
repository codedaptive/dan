"""cmd_tool_check: the tool-check command, tool_check at the git top of the current folder."""

from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.check_findings import CLEAN, COVERS_NOTHING, QUALITY, SECURITY_ONLY, check_findings
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.could_not_run import COULD_NOT_RUN, CouldNotRun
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


RULES_FILE = "tao.toml"
PASS, REFUSE = 0, 1
ENGINE_FAILED = 5
TAIL = 12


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
    except CouldNotRun as e:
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
    _show_missing_roots(ports, team, top)
    try:
        base = tool_check_base(ports, team, top)
        if lines := request_layout_refusals(ports, team, top, wo, base):
            report_layout_failure(ports.output, "tool-check", lines)
            return REFUSE
        r = _run_configured_check(ports, top, paths, rules, base, command)
    except (RuntimeError, GitError) as e:
        raise CouldNotRun(str(e)) from e
    return _check_result(ports, team, top, wo, r, rules, command is None)


def _show_missing_roots(ports: LandingPorts, team: Team, top: Path) -> None:
    if lacks := missing_root_files(ports, team, top):
        ports.output(f"tool-check: {top} lacks {', '.join(lacks)} that the repo has")


def _run_configured_check(
    ports: LandingPorts, top: Path, paths: list[str], rules: str, base: str, command: list[str] | None
) -> TextResult:
    if command is not None:
        return check_command_run(ports, top, command, base)
    if not ports.files.exists(top / rules):
        raise CouldNotRun(f"{rules} missing at the repository top")
    return cctao_check_run(ports, top, paths, rules, base)


def _check_result(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, rules: str, cctao: bool
) -> int:
    report = _report(r)
    if r.returncode == CLEAN:
        ports.output("tool-check: clean")
        return PASS
    report, stdout = report_at_top(report, r.stdout, rules) if cctao else (report, r.stdout)
    return _record(ports, team, top, wo, r, report, stdout, rules)


def _record(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, report: dict, stdout: str, rules: str
) -> int:
    """Return PASS after recording and printing findings for cctao exits 1, 4 and 6."""
    try:
        ids = record_tool_findings(ports, team, stdout, tool_check_key(ports, team, top, wo), rules=rules)
    except Exception as e:
        raise CouldNotRun(f"recording the findings failed: {e}", r.stderr, r.stdout) from e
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
        raise CouldNotRun(f"cctao's report is not a JSON object with exit {r.returncode}", r.stderr, r.stdout)
    check_findings(report, r)
    return report


def _exit_matches(value: object, code: int) -> bool:
    """value is an int equal to code; a bool is not an int here, since JSON true is not an exit code."""
    return isinstance(value, int) and not isinstance(value, bool) and value == code
