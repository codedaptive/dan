import os
import re

from harness_guard.command_start import command_start
from redirects import redirects
from shell_text import code_only

# What ends the simple command before a here-document operator: a separator, a newline or a subshell's `(`.
_STARTS = re.compile(r"[;&|(\n]")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
# A pipe (`|` or `|&`, not `||` and not the `>|` redirect) or a process substitution (`<(`, `>(`).
_ONWARD = re.compile(r"(?<![|>])\|(?!\|)|[<>]\(")


def feeds_cat(cmd: str, at: int) -> bool:
    """Whether the here-document operator at `at` in cmd feeds a cat whose output goes to no command: the command word
    of the simple command holding it (its text since the last separator, newline or `(` outside quotes, split at
    whitespace), after leading shell keywords (command_start), NAME=value assignments and redirects with their operands
    (redirects), has the basename `cat`; the operator sits in no command or process substitution (_substituted), and
    no pipe or process substitution follows it anywhere in the command's code (_ONWARD), which could hand the body to
    a command (`(cat <<'EOF' ...) | sh`, `cat <<'EOF' > >(sh)`). A quoted word, or one that whitespace splits, is never
    read as cat, so a doubtful command keeps its body."""
    code = code_only(cmd)
    if _substituted(code[:at]) or _ONWARD.search(code, at):
        return False
    start = max((m.end() for m in _STARTS.finditer(code, 0, at)), default=0)
    words = redirects(cmd[start:at].split())[0]
    words = words[command_start(words):]
    while words and _ASSIGNMENT.match(words[0]):
        words = words[1:]
    return bool(words) and os.path.basename(words[0]) == "cat"


def _substituted(code):
    """Whether the end of `code` lies inside a `$(...)`, `<(...)`, `>(...)` or backtick command still open there."""
    opened, backtick = [], False
    for i, c in enumerate(code):
        if c == "`":
            backtick = not backtick
        elif c == "(":
            opened.append(code[i - 1:i] in ("$", "<", ">"))
        elif c == ")" and opened:
            opened.pop()
    return backtick or any(opened)
