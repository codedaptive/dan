from __future__ import annotations


def send_move_note(team: Team, notes: dict[str, list[str]]) -> None:
    """Send one run of moves' notes (outcome -> zone names, from note_move) to the orchestrator as one NOTE, each
    outcome with its count and names, in the order they were found; send nothing when notes is empty."""
    if notes:
        team.notify(team.c("orchestrator", "orc"), "NOTE", "zone moves: " + "; ".join(
            f"{outcome} ({len(names)}): {', '.join(names)}" for outcome, names in notes.items()))
