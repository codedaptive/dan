"""The waiting items that may start or wake a session."""
from .ride import _ride


def real(items):
    """The items that may start or wake a session: everything but ride-along messages."""
    return [it for it in (items or []) if not _ride(it)]
