from __future__ import annotations


def note_move(team: Team, before: object, value: str, line: str, note: str) -> None:
    """Tell of a zone move's result once per change of its moves-record value: when `before` (the previous record's
    value) is not `value`, print line and send note to the orchestrator as a NOTE; otherwise do nothing."""
    if before != value:
        print(line)
        team.notify(team.c("orchestrator", "orc"), "NOTE", note)
