from zone_guard.config import PROTECTED


def protected(p):
    return any(p == r or p.startswith(r + "/") for r in PROTECTED)
