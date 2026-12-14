"""The lane's zone (CODETEAM_ZONE), or . when the session names none."""


def _zone_dir(*, ports):
    """The lane's zone (CODETEAM_ZONE), or . when the session names none: the DIR a check gets when its caller
    names no DIR (a plain `make zone-check`, the zone suite, a product's own suite key). Orc-Moot #3990, D354."""
    return ports.env.get("CODETEAM_ZONE", "").strip().strip("/") or "."
