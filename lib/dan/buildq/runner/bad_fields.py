from __future__ import annotations

_NUMBERS = ("cost", "started", "finished")  # prices, budget sums, start order, prune age
_STRINGS = ("team", "worktree")  # the round robin's and team slot's key, and the tree a running job holds


def bad_fields(job: dict) -> dict[str, str]:
    """Each job field the runner computes with that holds the wrong type, in field order, with what it must be ("a
    number" or "a string"); {} when none does. A field that is absent or None is never bad. A number is an int or a
    float, and not a bool, though Python counts a bool as an int: a job file's `true` is never a time or a price."""
    bad = {field: "a number" for field in _NUMBERS
           if (value := job.get(field)) is not None and (isinstance(value, bool) or not isinstance(value, (int, float)))}
    return bad | {field: "a string" for field in _STRINGS
                  if (value := job.get(field)) is not None and not isinstance(value, str)}
