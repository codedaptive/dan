# remote_failure_lines: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def remote_failure_lines(a: dict, C: str) -> str:
    """The failure lines of the validation machine's whole log for C, chosen there by grep with FAILURE_LINES: the
    result keeps only the log's tail, which may hold none of them (moot, 2026-11-11: two Rust failures were recorded
    as 'suite'). A local run reads its own log through failure_lines."""
    try:
        r = ssh(a, f"grep -hE {shlex.quote(FAILURE_LINES)} ~/land-check-logs/{C}.log 2>/dev/null | tail -400",
                timeout=120)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout if r.returncode in (0, 1) else ""
