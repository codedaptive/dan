from zone_guard.denied import Denied


def deny(what):
    raise Denied(what)
