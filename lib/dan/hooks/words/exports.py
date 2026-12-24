from collections import ChainMap
from collections.abc import Callable, Mapping


def exports(words: list[str], *, variables: Mapping[str, str] | None = None,
            expand: Callable[[str, Mapping[str, str]], str] | None = None) -> dict[str, str]:
    if _exporting(words):
        pairs = (w.partition("=") for w in words[1:])
        if expand is None and variables is not None:
            return _declared(pairs, variables)
        return {name: expand(value, variables) if expand and variables is not None else value
                for name, eq, value in pairs if eq and name.isidentifier()}
    if expand and variables is not None:
        return _assignments(words, variables, expand)
    return {}


def _declared(pairs, variables):
    result = {}
    for name, eq, value in pairs:
        if not name.isidentifier():
            continue
        if eq:
            result[name] = value
        else:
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


def _exporting(words):
    return words[:1] == ["export"] or (words[:1] in (["declare"], ["typeset"])
                                       and any("x" in w for w in words[1:] if w[:1] == "-"))
