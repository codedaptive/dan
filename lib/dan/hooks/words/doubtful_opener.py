import re

from dan.hooks.words.house_heredoc import house_heredoc

_DOUBTFUL_TAIL = re.compile(r"^[^ \t;&|()<>]|=\(|\w\[|\\$|<<")
_COMPLETE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|\\.""")
_QUOTES = frozenset("'\"`")


def doubtful_opener(cmd: str, m: re.Match[str], closer: str) -> bool:
    if closer in (")", "`") and not house_heredoc(cmd, m):
        if not _QUOTES.isdisjoint(cmd[cmd.index("\n", m.start()):m.end()]):
            raise ValueError("a here-doc body inside $( ) holds a quote the guard cannot place")
        return True
    end = m.end("word") + len(m["quote"])
    tail = cmd[end:cmd.index("\n", end)]
    if _DOUBTFUL_TAIL.search(tail):
        return True
    return not _QUOTES.isdisjoint(_COMPLETE.sub("", tail))
