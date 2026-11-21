import re
import shlex

# ---------------------------------------------------------------- shell parsing

_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


def _strip_heredocs(cmd):
    return _HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], cmd)


def tokens(cmd):
    cmd = _strip_heredocs(cmd).replace("\\\n", " ").replace("\n", " ; ")
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    return list(lx)
