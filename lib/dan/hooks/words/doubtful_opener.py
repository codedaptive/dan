import re

from dan.hooks.words.house_heredoc import house_heredoc

_DOUBTFUL_TAIL = re.compile(r"^[^ \t;&|()<>]|=\(|\w\[|\\$|<<")
_COMPLETE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|\\.""")
_QUOTES = frozenset("'\"`")
_PLAIN_BODY = re.compile(r"[^$`\\#<]*\Z")


def doubtful_opener(cmd: str, m: re.Match[str], closer: str) -> bool:
    end = m.end("word") + len(m["quote"])
    newline = cmd.index("\n", end)
    tail = cmd[end:newline]
    unbalanced = not _QUOTES.isdisjoint(_COMPLETE.sub("", tail))
    clean_tail = not unbalanced and not _DOUBTFUL_TAIL.search(tail)
    if clean_tail and not (closer in (")", "`") and house_heredoc(cmd, m) is None):
        return False
    body = cmd[newline:m.end()]
    if clean_tail and closer == ")" and m["quote"] and _PLAIN_BODY.match(body):
        remaining = _COMPLETE.sub("", body) + cmd[m.end():]
    else:
        remaining = cmd[newline:]
    if unbalanced or not _QUOTES.isdisjoint(remaining):
        raise ValueError("a doubtful here-doc opener leaves a quote or backtick the guard cannot place")
    return True
