from collections import ChainMap

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.shell_value import shell_value


def prefix_readings(words, variables):
    """`words` expanded from `variables` (shell_value), a word it cannot know kept as written, once for each way a
    shell reads the VAR=value prefixes of one command: in turn, each value seeing the prefixes before it, and at once,
    each seeing only `variables`. With `H=/outer; H=/x V=$H/dd cmd`, zsh gives V=/x/dd; bash 3.2 gives V=/outer/dd
    when H is a plain shell variable but V=/x/dd when H is already exported. The guard does not know which names are
    exported (bash_target.py carries plain assignments as if they were), so it judges both readings. (A statement made
    only of assignments, `H=/x V=$H/dd`, gives V=/x/dd in both shells; bash_target.py records those into `variables`.)
    The words after the prefixes
    see only `variables` in both, each first replaced by the words its braces expand to (brace_words), as the shells
    expand braces before variables; one with too many to expand is kept as written. One reading when the two agree;
    the caller refuses if either lands a write in the harness."""
    in_turn, at_once = _expanded(words, variables, True), _expanded(words, variables, False)
    return [in_turn] if in_turn == at_once else [in_turn, at_once]


def _expanded(words, variables, in_turn):
    """`words` expanded, each leading VAR=value word also seeing the ones before it when `in_turn`."""
    scope, out = ChainMap({}, variables), []
    for word in words:
        name, eq, _ = word.partition("=")
        if scope is not variables and eq and name.isidentifier():
            out.append(_value(word, scope))
            if in_turn:
                scope.maps[0][name] = out[-1].partition("=")[2]
            continue
        scope = variables
        out += [_value(w, variables) for w in brace_words(word) or [word]]
    return out


def _value(word, variables):
    """`word` expanded from `variables`, or as written when shell_value cannot know it."""
    value = shell_value(word, variables)
    return word if value is None else value
