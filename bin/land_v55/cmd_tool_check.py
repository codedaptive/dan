"""cmd_tool_check: the check slot's tool check, Tao's cctao run on the paths the slot gives or [land] check_command
when it is set, with its findings recorded (S-54, S-55)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# cctao's exit codes (Tao's caller contract, S-15; SPEC-baseline's precedence 1, 5, 3, 4, 6, 0): 0 clean or
# warnings only, 1 a quality error, 4 security errors only, 6 a repository rule whose paths match no file (listed in
# the report's covers_nothing). 6 passes like 4: it is a fault in the rule file, not in the work order's code. Every
# other code (2 setup, 3 a rule not available, 5 an engine failed, a signal) means the check did not run whole, so it
# is never clean. tool-check exits ENGINE_FAILED on cctao's 5 and COULD_NOT_RUN on every other cause.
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


def cmd_tool_check(team: Team, a: object) -> None:
    """Run cctao check at the git top of the current folder on a.paths (cctao_check_run), with [land] check_rules
    (RULES_FILE by default) as the rule file and tool_check_base's commit as the base, and exit through sys.exit: 0
    when cctao exits 0, 4 or 6, 1 when it exits 1, 5 when it exits 5, 2 when the check could not run for any other
    cause. Everything goes to stdout. When [land] check_command is set, its argv with {base} replaced by that commit
    runs at the top in place of cctao (check_command_run), with no paths; its exit codes, report and stderr are read as
    cctao's below ("cctao" then means whichever ran), and check_rules is still the rule file named.

    Exit 0 prints "tool-check: clean". On exit 1, 4 or 6 under cctao each finding's path is made relative to the
    repository top (report_at_top: cctao gives it relative to the rule file's folder); check_command's paths are taken as
    already relative to the top. The report is recorded with record_tool_findings under tool_check_key(team, top,
    a.wo), at the rule file; then each severity-"error" finding is printed in report order as
    `<path>:<line> Reason: <rule> <what> (<kind>)`, or `<path> Reason: ...` when its line is null; then each
    covers_nothing entry as `<rule file> Reason: <rule> covers nothing (rule-file)`; then a last line naming the IDs:
    "tool-check: passes with security findings only" on 4, "tool-check: passes with rules that cover nothing" on 6,
    "tool-check: REFUSED" on 1. The check could not run when git rev-parse fails, tool_check_base, cctao_check_run or
    check_command_run raises RuntimeError (check_command is not a non-empty list of str, or it could
    not start), cctao exits with any other code, its stdout is not a JSON object whose int (not bool) "exit"
    equals its exit code, an exit 6 report has no non-empty covers_nothing list or holds a severity-"error" finding
    whose kind is not "security", or the key or the recorder raises an Exception: then, after the last 12 lines of
    cctao's stdout and then of its stderr when cctao ran, the last line is "tool-check: REFUSED: the check could not run:
    <why>", and the exit is 5 when cctao exited 5, else 2. Nothing is recorded when cctao's exit code or report is
    wrong.

    First the root files top lacks (missing_root_files) print as "tool-check: <top> lacks <files> that the repo has";
    then, under cctao, a missing rule file means the check could not run: "<rules> missing at the repository top"."""
    top = _top()
    rules = host.os.path.expanduser(team.c("check_rules", RULES_FILE))
    command = team.c("check_command", None)
    lacks = host.missing_root_files(team, top)
    if lacks:
        print(f"tool-check: {top} lacks {', '.join(lacks)} that the repo has")
    if command is None and not (top / rules).exists():
        _could_not_run(f"{rules} missing at the repository top")
    try:
        base = host.tool_check_base(team, top)
        r = (host.cctao_check_run(top, a.paths, rules, base) if command is None
             else host.check_command_run(top, command, base))
    except RuntimeError as e:
        _could_not_run(str(e))
    if r.returncode not in (CLEAN, QUALITY, SECURITY_ONLY, COVERS_NOTHING):
        _could_not_run(f"cctao exited {r.returncode}", r.stderr, r.stdout,
                       ENGINE_FAILED if r.returncode == ENGINE_FAILED else COULD_NOT_RUN)
    report = _report(r.stdout)
    if report is None or not _exit_matches(report.get("exit"), r.returncode):
        _could_not_run(f"cctao's report is not a JSON object with exit {r.returncode}", r.stderr, r.stdout)
    if r.returncode == COVERS_NOTHING:
        _check_covers_nothing(report, r)
    if r.returncode == CLEAN:
        print("tool-check: clean")
        host.sys.exit(PASS)
    report, stdout = host.report_at_top(report, r.stdout, rules) if command is None else (report, r.stdout)
    _record(team, top, a.wo, r, report, stdout, rules)


def _top() -> Path:
    """The git top of the current folder; exits through _could_not_run when git rev-parse fails."""
    try:
        git = host.subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    except OSError as e:
        _could_not_run(f"git rev-parse: {e}")
    if git.returncode:
        _could_not_run(f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}")
    return host.Path(git.stdout.strip())


def _check_covers_nothing(report: dict, r: subprocess.CompletedProcess) -> None:
    """Exit through _could_not_run when an exit 6 report lists no rule in covers_nothing or holds a quality error."""
    covers_nothing = report.get("covers_nothing")
    if not (isinstance(covers_nothing, list) and covers_nothing):
        _could_not_run("cctao exited 6 but its report lists no rule in covers_nothing", r.stderr, r.stdout)
    # 1 ranks above 6, so an exit 6 report holding a quality error contradicts itself, and passing it would let the
    # error through. A security error on a 6 is recorded and passes, as on 4: rule 12, a security finding never stops
    # work.
    findings = report.get("findings")
    if isinstance(findings, list) and any(
            isinstance(f, dict) and f.get("severity") == "error" and f.get("kind") != "security" for f in findings):
        _could_not_run("cctao exited 6 but its report holds a quality error", r.stderr, r.stdout)


def _record(team: Team, top: Path, wo: str | None, r: subprocess.CompletedProcess, report: dict, stdout: str,
            rules: str) -> NoReturn:
    """Record the findings of a run that exited 1, 4 or 6 (report, and stdout its JSON, with paths relative to the
    repository top), print the error ones, the rules that cover nothing (in rule file rules) and the last line, and
    exit."""
    # cctao's exit 1 wins over 4, so a run with a quality error and a security error exits 1: the recorder runs on both,
    # so the security finding is recorded open either way (fact eff0e06b).
    try:
        ids = host.record_tool_findings(team, stdout, host.tool_check_key(team, top, wo), rules=rules)
    except Exception as e:  # findings that are not recorded are not counted, so the run is never clean
        _could_not_run(f"recording the findings failed: {e}", r.stderr, r.stdout)
    host.print_tool_findings(report, rules)
    recorded = ", ".join(ids) or "none new"
    if r.returncode == SECURITY_ONLY:
        # Rule 12: a security finding never refuses; it is recorded open and fixed forward.
        print(f"tool-check: passes with security findings only (recorded: {recorded})")
        host.sys.exit(PASS)
    if r.returncode == COVERS_NOTHING:
        # A rule that covers nothing is a fault in the rule file, not in the work order's code, so it passes like 4.
        print(f"tool-check: passes with rules that cover nothing (recorded: {recorded})")
        host.sys.exit(PASS)
    print(f"tool-check: REFUSED: cctao found a quality error (recorded: {recorded})")
    host.sys.exit(REFUSE)


def _report(stdout: str) -> dict | None:
    """stdout as a JSON object, or None."""
    try:
        data = host.json.loads(stdout)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _exit_matches(value: object, code: int) -> bool:
    """value is an int equal to code; a bool is not an int here, since JSON true is not an exit code."""
    return isinstance(value, int) and not isinstance(value, bool) and value == code


def _could_not_run(why: str, stderr: str = "", stdout: str = "", code: int = COULD_NOT_RUN) -> NoReturn:
    """Print stdout's last TAIL lines, then stderr's, then the could-not-run line last, and exit code."""
    for line in stdout.splitlines()[-TAIL:] + stderr.splitlines()[-TAIL:]:
        print(f"  {line}")
    print(f"tool-check: REFUSED: the check could not run: {why}")
    host.sys.exit(code)
