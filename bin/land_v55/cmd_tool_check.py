"""cmd_tool_check: the check slot's tool check, Temperare's tm run on the paths the slot gives, with its findings
recorded (S-54, S-55)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# tm's exit codes (Temperare's caller contract, S-15): 0 clean or warnings only, 1 a quality error, 4 security errors
# only. Every other code (2 setup, 3 a rule not available, 5 an engine failed, a signal) means the check did not run
# whole, so it is never clean.
CLEAN, QUALITY, SECURITY_ONLY = 0, 1, 4
PASS, REFUSE, COULD_NOT_RUN = 0, 1, 2
TAIL = 12


def cmd_tool_check(team: Team, a: object) -> None:
    """Run tm check at the git top of the current folder on a.paths (tm_check_run) and exit through sys.exit: 0 when
    tm exits 0 or 4, 1 when it exits 1, 2 when the check could not run. Everything goes to stdout.

    Exit 0 prints "tool-check: clean". On exit 1 or 4 the report is recorded with record_tool_findings under
    tool_check_key(team, top, a.wo), each severity-"error" finding is printed as `<path>:<line> Reason: <rule> <what>
    (<kind>)` in report order, and a last line names the recorded IDs: "tool-check: passes" on 4, "tool-check:
    REFUSED" on 1. The check could not run when git rev-parse fails, tm_check_run raises RuntimeError, tm exits with
    any other code, its stdout is not a JSON object whose int (not bool) "exit" equals its exit code, or the key or the
    recorder raises an Exception: then, after the last 12 lines of tm's stderr when tm ran, the last line is
    "tool-check: REFUSED: the check could not run: <why>". Nothing is recorded when tm's exit code or report is
    wrong."""
    try:
        git = host.subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    except (host.subprocess.TimeoutExpired, OSError) as e:
        _could_not_run(f"git rev-parse: {e}")
    if git.returncode:
        _could_not_run(f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}")
    top = host.Path(git.stdout.strip())
    try:
        r = host.tm_check_run(top, a.paths)
    except RuntimeError as e:
        _could_not_run(str(e))
    if r.returncode not in (CLEAN, QUALITY, SECURITY_ONLY):
        _could_not_run(f"tm exited {r.returncode}", r.stderr)
    report = _report(r.stdout)
    if report is None or not _exit_matches(report.get("exit"), r.returncode):
        _could_not_run(f"tm's report is not a JSON object with exit {r.returncode}", r.stderr)
    if r.returncode == CLEAN:
        print("tool-check: clean")
        host.sys.exit(PASS)
    _record(team, top, a.wo, r, report)


def _record(team: Team, top: Path, wo: str | None, r: subprocess.CompletedProcess, report: dict) -> NoReturn:
    """Record the findings of a run that exited 1 or 4, print the error ones and the last line, and exit."""
    # tm's exit 1 wins over 4, so a run with a quality error and a security error exits 1: the recorder runs on both,
    # so the security finding is recorded open either way (fact eff0e06b).
    try:
        ids = host.record_tool_findings(team, r.stdout, host.tool_check_key(team, top, wo))
    except Exception as e:  # findings that are not recorded are not counted, so the run is never clean
        _could_not_run(f"recording the findings failed: {e}", r.stderr)
    # The recorder has checked the report: findings is a list of objects, each error one with its fields.
    for f in report["findings"]:
        if f.get("severity") == "error":
            print(f"{f['path']}:{f['line']} Reason: {f['rule']} {f['what']} ({f['kind']})")
    recorded = ", ".join(ids) or "none new"
    if r.returncode == SECURITY_ONLY:
        # Rule 12: a security finding never refuses; it is recorded open and fixed forward.
        print(f"tool-check: passes with security findings only (recorded: {recorded})")
        host.sys.exit(PASS)
    print(f"tool-check: REFUSED: tm found a quality error (recorded: {recorded})")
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


def _could_not_run(why: str, stderr: str = "") -> NoReturn:
    """Print stderr's last TAIL lines, then the could-not-run line last, and exit COULD_NOT_RUN."""
    for line in stderr.splitlines()[-TAIL:]:
        print(f"  {line}")
    print(f"tool-check: REFUSED: the check could not run: {why}")
    host.sys.exit(COULD_NOT_RUN)
