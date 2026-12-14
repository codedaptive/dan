from __future__ import annotations

from pathlib import Path

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_problem(manifest: Path) -> str | None:
    """Why the manifest at path manifest names a `[land] history` codeteam cannot run, or None for an absent or
    "ccwuji" history: Workflow.history reads it and refuses any other value, or a `land` that is not a
    table, with a JjError whose message is the answer."""
    from dan.model.errors import JjError
    from dan.program.wujiflow import workflow

    try:
        workflow().history(str(manifest))
    except JjError as error:
        return str(error)
    return None
