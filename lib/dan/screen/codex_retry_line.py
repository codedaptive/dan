from .codex_status import codex_status


def codex_retry_line(text: str) -> str | None:
    """Codex's status line when it is the Reconnecting... wait, else None."""
    status = codex_status(text)
    return status if status and status.startswith("Reconnecting") else None
