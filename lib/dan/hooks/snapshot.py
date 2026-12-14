"""Run `<ccwuji> snapshot --actor codeteam-zone-guard` in the working folder; log a failure to the guard's log.

Started detached by zone_guard.ccwuji_snapshot from the Stop or SubagentStop hook, so nobody reads its exit or
output: a non-zero exit, or a binary that cannot start, is written through zone_guard.log as one
`ccwuji_snapshot_failed` line in zone_guard.config's LOG (~/.claude/audit/hook-events.log),
with the last non-empty stderr line, else the last non-empty stdout line.
Usage: ccwuji-snapshot-run.py <ccwuji binary>
"""

from dan.model.errors import ProcessError


def run(proc, session, ccwuji: str) -> None:
    def failure(status, reason):
        from dan.hooks.zone_guard.log import log
        ctx = session()
        log(ctx, "ccwuji_snapshot_failed", f"{status} in {ctx.cwd}: {reason}")

    try:
        done = proc.run([ccwuji, "snapshot", "--actor", "codeteam-zone-guard"])
    except ProcessError as e:
        failure("cannot start", e)
        return
    if done.returncode:
        # The binary prints a refusal on stdout, so stdout's last line stands in when stderr has none.
        lines = [line for out in (done.text(), done.error_text()) for line in out.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        failure(done.returncode, last)
