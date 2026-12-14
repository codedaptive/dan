"""The messages that go in a session's next prompt."""
from dan.model.mail import RUNTIME

from .constants import BUNDLE_MAX
from .real import real
from .ride import _ride


def _kind(item):
    return item[2] if len(item) > 2 else ""


def bundle(items, now, gather_s):
    """The mids to deliver now from a session's waiting items [(mid, ts_epoch[, kind[, ride]])],
    oldest first, or () to wait. A runtime command goes alone, in order. Messages go together, up to
    BUNDLE_MAX, once the oldest real one has waited gather_s (so a burst arrives as one prompt, and
    no message waits longer than gather_s for company). Ride-along messages go only with a real
    one, never alone."""
    if not items:
        return ()
    if _kind(items[0]) == RUNTIME:
        return (items[0][0],)
    head = []
    for it in items:
        if _kind(it) == RUNTIME:
            break
        head.append(it)
    reals = real(head)
    if not reals and len(head) < len(items):
        # Only ride-alongs before a runtime command: they cannot go alone, so the command goes next and they wait
        # for a real message after it. Without this the command was never first and nothing was ever delivered
        # again (aimodel's orchestrator, 2026-11-06: 124 messages stuck for 3 h behind a /compact queued after
        # 19 patrol notes).
        return (items[len(head)][0],)
    if not reals or now - reals[0][1] < gather_s:
        return ()
    # The real messages first (they are the reason for the wake), then ride-alongs, up to the cap.
    ordered = reals + [it for it in head if _ride(it)]
    return tuple(it[0] for it in ordered[:BUNDLE_MAX])
