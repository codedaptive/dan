from collections import ChainMap
from collections.abc import Callable, Mapping

from dan.hooks.words.shell_value import shell_value


def exports(words: list[str], variables: Mapping[str, str],
            unquote: Callable[[str], str] = lambda value: value) -> dict[str, str]:
    """The variables a part gives the parts after it: each of a part made only of NAME=VALUE words, which sets shell
    variables (carried as if exported: HOME already is, and for git's variables carrying one that is not can only
    over-refuse), and the NAME=VALUE words of an `export`, `declare -x` or `typeset -x` part (an `x` in any short
    option cluster, `-gx` included); {} for any other part. A NAME given without a value exports what the shell
    already holds, which the guard cannot see. Each VALUE is expanded from `variables` as it is recorded (_value);
    in a part made only of assignments each also sees the ones before it, as the shell assigns them in turn."""
    if assigned := _assignments(words, variables, unquote):
        return assigned
    if not _exporting(words):
        return {}
    pairs = (w.partition("=") for w in words[1:])
    return {name: _value(value, variables, unquote) for name, eq, value in pairs if eq and name.isidentifier()}


def _assignments(words, variables, unquote):
    """The NAME=VALUE pairs of a part made only of such words, expanded in turn; {} for any other part."""
    pairs = [w.partition("=") for w in words]
    if not all(eq and name.isidentifier() for name, eq, _ in pairs):
        return {}
    assigned = {}
    for name, _, value in pairs:
        assigned[name] = _value(value, ChainMap(assigned, variables), unquote)
    return assigned


def _value(value, variables, unquote):
    """`value` expanded from `variables` and passed through `unquote`, or as written when shell_value cannot know it,
    so it stays unknown."""
    expanded = shell_value(value, variables)
    return value if expanded is None else unquote(expanded)


def _exporting(words):
    """Whether `words` run `export`, or `declare`/`typeset` with an `x` among their options."""
    return words[:1] == ["export"] or (words[:1] in (["declare"], ["typeset"])
                                       and any("x" in w for w in words[1:] if w[:1] == "-"))
