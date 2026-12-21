from __future__ import annotations


def names_validate(team) -> bool:
    """The team's manifest names its quick validation command: a top-level `validate = "<command>"`, outside every
    table (SPEC v5.5 §10). Such a team has no Stage 7 run, no G9 and no post-G9 REQUEST to the publisher."""
    command = team.m.get("validate")
    return isinstance(command, str) and bool(command.strip())
