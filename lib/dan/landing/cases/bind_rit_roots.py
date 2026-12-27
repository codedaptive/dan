from functools import partial

from dan.integration.rit_roots import rit_roots


def bind_rit_roots(ports):
    ports.rit_roots = partial(rit_roots, files=ports.files)
    return ports
