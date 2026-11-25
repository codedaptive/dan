import os
import re

from harness_guard.command_start import command_start
from redirects import redirects
from shell_text import code_only

# What ends the simple command before a here-document operator: a separator, a newline or a subshell's `(`.
_STARTS = re.compile(r"[;&|(\n]")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")


def feeds_cat(cmd: str, at: int) -> bool:
    """Whether the here-document operator at `at` in cmd feeds cat: the command word of the simple command holding it
    (its text since the last separator, newline or `(` outside quotes, split at whitespace), after leading shell
    keywords (command_start), NAME=value assignments and redirects with their operands (redirects), has the basename
    `cat`. A quoted word, or one that whitespace splits, is never read as cat, so a doubtful command keeps its body."""
    start = max((m.end() for m in _STARTS.finditer(code_only(cmd[:at]))), default=0)
    words = redirects(cmd[start:at].split())[0]
    words = words[command_start(words):]
    while words and _ASSIGNMENT.match(words[0]):
        words = words[1:]
    return bool(words) and os.path.basename(words[0]) == "cat"
