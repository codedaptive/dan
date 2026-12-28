from collections.abc import Iterable
import re

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.runtime_built import runtime_built

_GLOB = frozenset("*?[^~#@!")
_SUBSCRIPT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\[(.+)\]", re.S)


def _subscripted(name: str) -> bool:
    match = _SUBSCRIPT.fullmatch(name)
    if not match:
        return False
    depth = 0
    for char in match[1]:
        depth += (char == "[") - (char == "]")
        if depth < 0:
            return False
    return depth == 0


def _plain(word: str, assigned: bool) -> bool:
    if runtime_built(word):
        return False
    if assigned:
        name = word.removesuffix("+")
        return _subscripted(name) or _GLOB.isdisjoint(name)
    return _GLOB.isdisjoint(word) and not word.endswith("+")


def refuse_runtime_names(names: Iterable[str], *, assigned: Iterable[str] = ()) -> None:
    for words, assigning in ((names, False), (assigned, True)):
        for word in words:
            if not _plain(word, assigning):
                deny(f"`{word}` is a variable name built when the line runs ($, a backtick or a glob), "
                     "so the guard cannot tell which variable it sets; write the name itself")
