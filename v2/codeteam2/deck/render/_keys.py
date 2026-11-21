"""The key line."""
from ._c import _c
from ._centre import _centre
from ._listed import _listed


def _keys(width):
    keys = [_c(key, "bold") + _c(f" {word}", "dim") for key, word in (
        ("↑↓ j k", "move"), ("⏎", "expand"), ("a", "all agents"), ("t", "team"), ("d", "disk now"), ("q", "quit"))]
    return _centre(_listed(keys, width), width)
