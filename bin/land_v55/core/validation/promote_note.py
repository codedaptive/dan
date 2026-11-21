# promote_note: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promote_note(team: Team, msg: str) -> None:
    """A failure after the base has moved: on stderr (the runner's log) and as a NOTE to team's orchestrator."""
    print(msg, file=sys.stderr)
    team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
