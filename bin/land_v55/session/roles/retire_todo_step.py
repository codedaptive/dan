from __future__ import annotations

from pathlib import Path

host: object  # set by bind in land_v55/session/__init__.py; this file reads none of it


def retire_todo_step(led: Path) -> str:
    """The paragraph, after the folders table, that has the seat move its open todo.md items to its task list and
    retire the file; "" when the ledger holds no todo.md."""
    # Role text, not launch code: only the seat can judge whether todo.md's open items are on its task list, so the
    # seat does the move; roles re-render at every launch (cmd_launch), so the paragraph goes once the file has moved.
    if not (led / "todo.md").exists():
        return ""
    return (f"\n\nOnce, at this start: put the open items of `{led / 'todo.md'}` on your task list, one task per "
            f"item with a short subject. Then `mkdir -p {led / 'retired'}` and move the file to "
            f"`{led / 'retired' / 'todo.md'}` (if that name is taken, pick a name that is free); "
            "never overwrite a file, never delete one.")
