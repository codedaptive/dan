"""The messages of the prompt a session is waited on for."""


def last_mids(rec):
    """The mids of the prompt a session is being waited on for (older state files: last_mid)."""
    if rec.get("last_mids"):
        return tuple(rec["last_mids"])
    return (rec["last_mid"],) if rec.get("last_mid") else ()
