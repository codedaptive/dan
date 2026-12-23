"""tool-check runs in the folder recorded for --wo, or at the current folder's git top."""

from __future__ import annotations

import json
from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.base_did_not_build import base_did_not_build
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.did_not_build import did_not_build
from dan.landing.checks.git_lfs_missing import git_lfs_missing
from dan.landing.checks.off_merge import off_merge
import dan.landing.checks.record as check_record
from dan.landing.checks.record import record_tool_check
from dan.landing.checks.tools import (
    cctao_check_run,
    check_command_run,
    print_tool_findings,
    report_at_top,
)
from dan.landing.findings.tools import record_tool_findings
from dan.landing.folders.roots import missing_root_files
from dan.ports.landing import LandingPorts
from dan.ports.landing_review import TextResult
from dan.ports.team import LandingTeam as Team


def cmd_tool_check(ports: LandingPorts, team: Team, a: object) -> None:
    """Run tool_check from anywhere in a.wo's recorded folder, taking relative paths from that folder.
    Without a recorded folder, run at the current folder's git top, refusing with exit 2 if rev-parse fails.
    Record findings and the result under a.wo's key (tool_check_key) and exit with the result."""
    rec = read_json(ports.files, team.wo_file(a.wo)) if a.wo else None
    if isinstance(rec, dict) and "tree" in rec:
        top = Path(rec["tree"])
        paths = [p if Path(p).is_absolute() else str(top / p) for p in a.paths]
    else:
        try:
            git = ports.run_tool(["git", "rev-parse", "--show-toplevel"])
            why = f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}" if git.returncode else ""
        except OSError as e:
            why = f"git rev-parse: {e}"
        if why:
            ports.output(f"tool-check: REFUSED: the check could not run: {why}")
            raise SystemExit(COULD_NOT_RUN)
        top = Path(git.stdout.strip())
        paths = a.paths
    raise SystemExit(tool_check(ports, team, top, a.wo, paths))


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
PASS, COULD_NOT_RUN = 0, 2
# cctao's 5 passed through as tool-check's exit, so a caller can tell an engine that failed (5) from a check that
# could not run (COULD_NOT_RUN, 2).
ENGINE_FAILED = 5
TAIL = 12


class _CouldNotRun(Exception):
    """The check could not run: why, cctao's stderr and stdout to show the tail of, and the exit code."""

    mode = "compare"

    def __init__(self, why: str, stderr: str = "", stdout: str = "", code: int = COULD_NOT_RUN):
        self.crates = did_not_build(stdout, stderr) if code == ENGINE_FAILED else []
        if self.crates:
            why += f"; did not build: {', '.join(self.crates)} (tool fault)"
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
    int (not bool) "exit" equals its exit code, an exit 6 report has no non-empty covers_nothing list or holds a
    severity-"error" finding whose kind is not "security", an exit 1 report holds no such finding, or the key or
    the recorder raises an Exception: then, after the last 12 lines of cctao's stdout and then of its stderr when cctao
    ran, the last line is "tool-check: REFUSED: the check could not run: <why>", and the exit is 5 when cctao exited 5,
    else 2. No findings are recorded when cctao's exit code or report is wrong.

    First the root files top lacks (missing_root_files) print as "tool-check: <top> lacks <files> that the repo has";
    then, under cctao, a missing rule file means the check could not run: "<rules> missing at the repository top"; and
    under cctao, a tracked file with filter=lfs and git-lfs off PATH means it could not run: "git-lfs not on PATH".
    A named member off its landing set's merge (off_merge) could not run on the right tree: the last line is
    "tool-check: REFUSED: the check could not run: <why>", the exit is 2 and nothing is recorded; a lookup that raises
    is a check that could not run. When cctao's exit 5 says a rule failed on the base (base_did_not_build), retry cctao
    once with --added-lines. Otherwise record_tool_check records every exit and the mode that judged the request
    (compare, own-tree: base did not build, or check_command) for the request folder's join (G1)."""
    if why := off_merge(ports, team, top, wo):
        ports.output(f"tool-check: REFUSED: the check could not run: {why}")
        return COULD_NOT_RUN
    crates = None
    head = _head(ports, top)
    try:
        code, mode = _check(ports, team, top, wo, paths)
    except _CouldNotRun as e:
        for line in e.stdout.splitlines()[-TAIL:] + e.stderr.splitlines()[-TAIL:]:
            ports.output(f"  {line}")
        ports.output(f"tool-check: REFUSED: the check could not run: {e.why}")
        code, mode, crates = e.code, e.mode, e.crates
    record_tool_check(ports, team, top, wo, paths, code, mode, did_not_build=crates, checked_head=head)
    return code


def _head(ports: LandingPorts, top: Path) -> str | None:
    try:
        return check_record.git_stdout(ports, top, "rev-parse", "HEAD")
    except RuntimeError:
        return None


def _check(ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str]) -> tuple[int, str]:
    """The check itself; raises _CouldNotRun when it could not run."""
    rules = ports.files.expanduser(team.c("check_rules", RULES_FILE))
    command = team.c("check_command", None)
    lacks = missing_root_files(ports, team, top)
    if lacks:
        ports.output(f"tool-check: {top} lacks {', '.join(lacks)} that the repo has")
    if command is None and not ports.files.exists((top / rules)):
        raise _CouldNotRun(f"{rules} missing at the repository top")
    if command is None and git_lfs_missing(ports, top):
        raise _CouldNotRun("git-lfs not on PATH")
    mode = "compare"
    try:
        base = tool_check_base(ports, team, top)
        if command is not None:
            mode = "check_command"
            r = check_command_run(ports, top, command, base)
        else:
            r = cctao_check_run(ports, top, paths, rules, base)
            if r.returncode == ENGINE_FAILED and base_did_not_build(r.stdout):
                mode = "own-tree: base did not build"
                ports.output(f"tool-check: the base {base} did not build; judging the request's own lines (--added-lines)")
                r = cctao_check_run(ports, top, paths, rules, base, added_lines=True)
    except RuntimeError as e:
        failure = _CouldNotRun(str(e))
        failure.mode = mode
        raise failure from e
    try:
        return _report(ports, team, top, wo, r, rules, command is None), mode
    except _CouldNotRun as e:
        e.mode = mode
        raise


def _report(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, rules: str, cctao: bool
) -> int:
    """Validate and report the result of the run that judged the request."""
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
    if r.returncode == COVERS_NOTHING:
        _check_covers_nothing(report, r)
    if r.returncode == QUALITY and not _holds_rule_error(report):
        raise _CouldNotRun("cctao exited 1 but its report holds no quality error", r.stderr, r.stdout)
    if r.returncode == CLEAN:
        ports.output("tool-check: clean")
        return PASS
    report, stdout = report_at_top(report, r.stdout, rules) if cctao else (report, r.stdout)
    return _record(ports, team, top, wo, r, report, stdout, rules)


def _check_covers_nothing(report: dict, r: TextResult) -> None:
    """Raise _CouldNotRun when an exit 6 report lists no rule in covers_nothing or holds a quality error."""
    covers_nothing = report.get("covers_nothing")
    if not (isinstance(covers_nothing, list) and covers_nothing):
        raise _CouldNotRun("cctao exited 6 but its report lists no rule in covers_nothing", r.stderr, r.stdout)
    if _holds_rule_error(report):
        raise _CouldNotRun("cctao exited 6 but its report holds a quality error", r.stderr, r.stdout)


def _holds_rule_error(report: dict) -> bool:
    """Whether report's findings list holds a severity-"error" finding whose kind is not "security"."""
    findings = report.get("findings")
    return isinstance(findings, list) and any(
        isinstance(f, dict) and f.get("severity") == "error" and f.get("kind") != "security" for f in findings
    )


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


def _exit_matches(value: object, code: int) -> bool:
    """value is an int equal to code; a bool is not an int here, since JSON true is not an exit code."""
    return isinstance(value, int) and not isinstance(value, bool) and value == code
