"""Whether a finished child wrote after its parent's last write, past the grace period."""


def _finished_after(children, last_write, th):
    """True when a finished child wrote more than the grace period after its parent's last write."""
    return any(c.get("finished") and c["last_write"] > last_write + th["child_grace_s"] for c in children)
