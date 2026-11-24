import os

from zone_guard.config import PKG_ROUTE
from zone_guard.deny import deny


def resolve(p, cwd):
    """The real absolute path of p from cwd; a path os cannot read (a NUL byte) is refused (Denied), never raised."""
    try:
        p = os.path.expanduser(str(p))
        if not os.path.isabs(p):
            p = os.path.join(cwd, p)
        return os.path.realpath(os.path.normpath(p))
    except ValueError as e:
        deny(PKG_ROUTE + f"the guard cannot read the path {p!r} ({e}), so it is refused")
