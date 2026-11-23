"""real_mail: the waiting messages that are real mail, not ride-alongs."""
from collections.abc import Iterable, Mapping


def real_mail(rows: Iterable[Mapping]) -> list:
    """The rows (as Store.pending returns them) whose `ride` is unset, in their given order.
    Real mail is a waiting message that is not a ride-along: a ride-along (row `ride` set, e.g. PATROL)
    is delivered only with real mail, so it alone neither counts as waiting nor wakes a session."""
    return [m for m in rows if not m["ride"]]
