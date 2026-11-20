"""The mail a starting session's first prompt carries."""


def first_prompt_mail(rows: list) -> list:
    """From a starting session's waiting non-runtime rows, oldest first: the rows before the first fresh one, or,
    when the first row is fresh, that row alone (a new session's context is already empty, so it needs no /clear).
    The rest waits for the loop."""
    cut = next((i for i, m in enumerate(rows) if m["fresh"] == 1), len(rows))
    return rows[:1] if cut == 0 else rows[:cut]
