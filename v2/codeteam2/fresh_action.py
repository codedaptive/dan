"""The loop's rule for a fresh message (store.py): /clear first, then the message alone in its own prompt."""
from .is_fresh import is_fresh
from .store import RUNTIME


def fresh_action(key: str, items: list, cleared_for: int | None, quiet: bool) -> tuple | None:
    """What plan does for a session whose next message is fresh (F), or None when it is not (plan bundles as usual).
    items: the session's waiting items [(mid, ts_epoch[, kind[, ride[, fresh]]])], oldest first. A runtime command
    ahead of any fresh item goes first, as always. F is the first fresh item when no real unmarked message is ahead
    of it (those go first: bundle stops before F); ride-alongs ahead of it wait, since F goes alone.
    quiet: the session is ready with no background work. Not quiet: () (nothing this tick). Quiet:
    ("clear", key, F) until its record says F was cleared (cleared_for), then ("deliver", key, (F,)): F alone,
    with no gather wait."""
    from .scheduler import _kind, _ride     # read at call time: scheduler imports this module
    for it in items:
        if _kind(it) == RUNTIME or not (is_fresh(it) or _ride(it)):
            return None
        if is_fresh(it):
            if not quiet:
                return ()
            return ("deliver", key, tuple(x[0] for x in items)) if cleared_for == it[0] else ("clear", key, it[0])
    return None
