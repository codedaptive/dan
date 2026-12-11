"""cmd_docs_next: print the docs queue's next job (SPEC v5.5 §26 step 2)."""
from __future__ import annotations

host: object


def cmd_docs_next(team: Team, a: object) -> None:
    """Print docs_next's answer for the team as JSON, `null` when no job is pending."""
    print(host.json.dumps(host.docs_queue_module().docs_next(team.root)))
