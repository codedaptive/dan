"""The name a session gave itself, from its transcript's agent-name and custom-title records."""

from collections.abc import Iterable


def session_name(records: Iterable[dict]) -> str | None:
    """The last non-empty agentName any record carries, else the last non-empty customTitle, else None."""
    agent_name = None
    custom_title = None
    for record in records:
        agent_name = record.get("agentName") or agent_name
        custom_title = record.get("customTitle") or custom_title
    return agent_name or custom_title
