"""The mail a starting session's first prompt carries."""


def first_prompt_mail(rows: list, resume: bool) -> list:
    """From a starting session's waiting non-runtime rows, oldest first: all of them when none is fresh and at least one
    is real (not ride-along); the rows before the first fresh one when real mail is among them; otherwise the fresh one
    alone for a new session, whose context is already empty so it needs no /clear, and nothing for a resumed one, whose
    context is not (the loop types /clear first). Ride-alongs go only with real mail, never alone: with no fresh row
    and no real mail, nothing. The rest waits for the loop."""
    cut = next((i for i, m in enumerate(rows) if m["fresh"] == 1), None)
    if cut is None:
        return rows if any(not m["ride"] for m in rows) else []
    if any(not m["ride"] for m in rows[:cut]):
        return rows[:cut]
    return [] if resume else [rows[cut]]
