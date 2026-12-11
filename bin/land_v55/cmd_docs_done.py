"""cmd_docs_done: mark docs jobs done (SPEC v5.5 §26 step 2)."""
from __future__ import annotations

host: object


def cmd_docs_done(team: Team, a: object) -> None:
    """Mark the docs queue done through job a.id; refused (exit 5) when no job has that id."""
    try:
        host.docs_queue_module().docs_done(team.root, a.id)
    except ValueError as e:
        host.die(f"docs-done refused: {e}", host.REFUSED)
