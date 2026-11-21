# kept_failure_lines: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def kept_failure_lines(a: dict, C: str) -> str:
    """The failure lines of the kept log of tier a's run at C: read here for a local tier, on the validation machine
    for a remote one; "" when the log is missing."""
    if not a.get("local"):
        return remote_failure_lines(a, C)
    log = Path.home() / "land-check-logs" / f"{C}.log"
    return failure_lines(log.read_text(errors="replace")) if log.exists() else ""
