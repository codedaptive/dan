"""Whether a record stands for the code as it is now."""
from dan.zone.code_hash import code_hash


def record_current(root, rec, snap, whole, *, ports):
    """A record stands for the code as it is now: same whole tree, or nothing in its scope changed."""
    if rec.get("hash") == whole:
        return True
    return bool(rec.get("scope")) and rec.get("scope_hash") == code_hash(root, rec["scope"], snap, ports=ports)
