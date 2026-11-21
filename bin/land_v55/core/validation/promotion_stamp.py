# promotion_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promotion_stamp(team: Team, h: str, base: str) -> None:
    """Queue a later stamp; a stamp failure is reported without holding the proven promotion."""
    try:
        stamp = stamp_docs(team, h, base)
    except (SystemExit, Exception) as ex:
        why = str(ex) if isinstance(ex, StampFailed) else f"{type(ex).__name__}: {ex} (the reason is in validate-run.log)"
        message = f"Document stamp failed for {h}: {why}\nPromoted without a stamp; its documents stay owed to the next one."
        print(message, file=sys.stderr)
        team.notify(team.c("orchestrator", "orc"), "NOTE", " | ".join(x.strip() for x in message.splitlines() if x.strip()))
        return
    if stamp:
        print(f"Document stamp {stamp} queued for landing; it reaches base with a later promotion.", file=sys.stderr)
