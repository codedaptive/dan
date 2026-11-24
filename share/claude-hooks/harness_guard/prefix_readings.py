from collections import ChainMap

from shell_value import shell_value


def prefix_readings(words, variables):
    """`words` expanded from `variables` (shell_value), a word it cannot know kept as written, once for each way a
    shell reads one part's leading VAR=value prefixes: zsh assigns them left to right, so each value sees the prefixes
    before it (`A=outer; A=inner B=$A cmd` gives B=inner); bash expands every prefix value before it assigns any, so
    each sees only `variables` (B=outer). The words after the prefixes see only `variables` in both. One reading when
    the two agree; the caller refuses if either lands a write in the harness."""
    in_turn, at_once = _expanded(words, variables, True), _expanded(words, variables, False)
    return [in_turn] if in_turn == at_once else [in_turn, at_once]


def _expanded(words, variables, in_turn):
    """`words` expanded, each leading VAR=value word also seeing the ones before it when `in_turn`."""
    scope, out = ChainMap({}, variables), []
    for word in words:
        value = shell_value(word, scope)
        out.append(word if value is None else value)
        name, eq, _ = word.partition("=")
        if scope is variables or not (eq and name.isidentifier()):
            scope = variables
        elif in_turn:
            scope.maps[0][name] = out[-1].partition("=")[2]
    return out
