from dan.model.errors import Denied


def deny(what, ask=None):
    raise Denied(what, ask)
