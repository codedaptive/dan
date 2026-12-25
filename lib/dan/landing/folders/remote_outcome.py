_CAUSES = (
    ("refused", ("[remote rejected]", "hook declined")),
    ("unreachable", ("could not read from remote", "not appear to be a git repository", "not a git repository",
                     "could not resolve host", "unable to access", "unable to connect", "connection ")),
)


def remote_outcome(reason: str) -> str:
    """What git's words say of a failed remote call: refused, unreachable or failed."""
    text = reason.lower()
    return next((outcome for outcome, marks in _CAUSES if any(mark in text for mark in marks)), "failed")
