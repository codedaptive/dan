from zone_guard.config import LANE, SWT, ZONE


def active():
    """A zone lane: the fence, the zone brief and the subagent rule apply."""
    return bool(ZONE) and ZONE != "." and bool(SWT) and bool(LANE)
