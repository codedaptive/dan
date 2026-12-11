from __future__ import annotations


def note_move(notes: dict[str, list[str]], before: object, value: str, line: str, outcome: str, zone: str) -> None:
    """Record a zone move's result once per change of its moves-record value: when `before` (the previous record's
    value) is not `value`, print line and add zone to notes under outcome; otherwise do nothing. Sends nothing:
    send_move_note sends a run's notes."""
    if before != value:
        print(line)
        notes.setdefault(outcome, []).append(zone)
