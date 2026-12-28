from collections import ChainMap
from collections.abc import Callable, Mapping

from dan.hooks.words.declared_pairs import declared_pairs


def exports(words: list[str], *, variables: Mapping[str, str] | None = None,
            expand: Callable[[str, Mapping[str, str]], str] | None = None) -> dict[str, str]:
    pairs = declared_pairs(words, exporting=True)
    if pairs is not None:
        return _declared(pairs, variables, expand)
    if expand and variables is not None:
        return _assignments(words, variables, expand)
    return {}


def _declared(pairs, variables, expand):
    result = {}
    for name, eq, value in pairs:
        base = name.removesuffix("+")
        if not base.isidentifier():
            continue
        if name != base:
            result[base] = "$" + base
        elif eq:
            result[name] = expand(value, variables) if expand and variables is not None else value
        elif expand is None and variables is not None:
            result.setdefault(name, variables.get(name, "$" + name))
    return result


def _assignments(words, variables, expand):
    pairs = [w.partition("=") for w in words]
    if not all(eq and name.isidentifier() for name, eq, _ in pairs):
        return {}
    assigned = {}
    for name, _, value in pairs:
        assigned[name] = expand(value, ChainMap(assigned, variables))
    return assigned
