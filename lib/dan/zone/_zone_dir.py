"""The lane's zone (CCDAN_ZONE), or . when the session names none."""
from dan.paths.env_name import env_name


def _zone_dir(*, ports):
    """The lane's zone (CCDAN_ZONE), or . when the session names none: the DIR a check gets when its caller
    names no DIR (a plain `make zone-check`, the zone suite, a product's own suite key)."""
    return ports.env.get(env_name("CODETEAM_ZONE"), "").strip().strip("/") or "."
