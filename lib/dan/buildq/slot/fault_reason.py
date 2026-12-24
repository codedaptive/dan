from dan.model.errors import QueueUnavailable


def fault_reason(e: Exception) -> str:
    """The reason line for an admission fault: a QueueUnavailable's own message, else the error's type and text."""
    return str(e) if isinstance(e, QueueUnavailable) else f"{type(e).__name__}: {e}"
