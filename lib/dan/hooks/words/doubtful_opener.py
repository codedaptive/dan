import re

from dan.hooks.words.house_heredoc import house_heredoc

_DOUBTFUL_TAIL = re.compile(r"^[^ \t;&|()<>]|=\(|\w\[|\\$|<<")
_COMPLETE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|\\.""")
_QUOTES = frozenset("'\"`")


def doubtful_opener(cmd: str, m: re.Match[str], closer: str) -> bool:
    end = m.end("word") + len(m["quote"])
    newline = cmd.index("\n", end)
    tail = cmd[end:newline]
    unbalanced = not _QUOTES.isdisjoint(_COMPLETE.sub("", tail))
    if not (unbalanced or _DOUBTFUL_TAIL.search(tail) or (closer in (")", "`") and not house_heredoc(cmd, m))):
        return False
    if unbalanced or not _QUOTES.isdisjoint(cmd[newline:]):
        raise ValueError("a doubtful here-doc opener leaves a quote or backtick the guard cannot place")
    return True
