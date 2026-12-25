def kept_line(wo: str, reason: str) -> str:
    """The one line a kept request folder gets: why it was kept, and the command that removes it."""
    return f"kept {wo}: {reason}; folder-remove {wo} removes it"
