from zone_guard.denied import Denied


def deny(what, ask=None):
    raise Denied(what, ask)
