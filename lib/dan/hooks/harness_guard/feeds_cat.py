import os
import re

from dan.hooks.words.command_newlines import command_newlines
from dan.hooks.harness_guard.command_start import command_start
from dan.hooks.words.redirects import redirects
from dan.hooks.words.shell_text import code_only

# What ends the simple command before a here-document operator: a separator, a newline or a subshell's `(`.
_STARTS = re.compile(r"[;&|(\n]")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
# What may come before a `{` or `}` that is a group's keyword, not a brace in a word (`${x}`, `{a,b}`).
_KEYWORD_BEFORE = " \t\n;&|("


def feeds_cat(cmd: str, at: int) -> bool:
    """Whether the here-document operator at `at` in cmd feeds a cat whose output goes to no command: the command word
    of the simple command holding it (its text since the last separator, newline or `(` outside quotes, split at
    whitespace), after leading shell keywords (command_start), NAME=value assignments and redirects with their operands
    (redirects), has the basename `cat`; the operator sits in no command or process substitution (_substituted), and
    no pipe or process substitution hands the cat's output on (_onward). A quoted word, or one that whitespace splits,
    is never read as cat, so a doubtful command keeps its body."""
    code = code_only(cmd)
    if _substituted(code[:at]) or _onward(cmd, code, at):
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


def _onward(cmd, code, at):
    """Whether a pipe (`|`, `|&`; not `||` or the `>|` redirect) or a process substitution (`<(`, `>(`) follows the
    operator at `at` in `code` (cmd's code_only) before the pipeline or list holding the cat ends: an `;`, `&&`, `||`,
    `&` (not one of a redirect: `>&`, `&>`, `<&`; a `|&` is a pipe, counted) or a newline ending a command
    (command_newlines) at the cat's group depth. When the cat sits in groups (`( ... )`, `{ ...; }`) opened before the operator (_open_groups), the
    rest of such a group is passed over at its end and what follows its `)` or `}` is read the same way, so a pipe
    after a group holding the cat counts. A process substitution anywhere before that end counts (in the passed-over
    rest of a group too), as does a pipe in a nested group: where unsure, the body is kept."""
    ends, groups, depth, skipping, i = command_newlines(cmd), _open_groups(code[:at]), 0, False, at
    while i < len(code):
        c, pair, before = code[i], code[i:i + 2], code[i - 1:i]
        if c == "\\":
            i += 2
            continue
        if pair in ("<(", ">("):
            return True
        if c == "(" or _group_word(code, i, "{"):
            depth += 1
        elif c == ")" or _group_word(code, i, "}"):
            depth -= 1
            if depth < 0:
                depth, groups, skipping = 0, groups - 1, False
        elif pair == "||" or c == ";" or i in ends or c == "&" and before not in "<>|" and code[i + 1:i + 2] != ">":
            if depth == 0 and not skipping:
                if not groups:
                    return False
                skipping = True
            i += 2 if pair in ("||", "&&") else 1
            continue
        elif c == "|" and before != ">" and not skipping:
            return True
        i += 1
    return False


def _open_groups(code):
    """How many `(` and `{` groups are open at the end of `code`."""
    depth = 0
    for i, c in enumerate(code):
        depth += (c == "(" or _group_word(code, i, "{")) - (c == ")" or _group_word(code, i, "}"))
    return max(depth, 0)


def _group_word(code, i, brace):
    """Whether code[i] is `brace` standing as a group's keyword: led by the start or _KEYWORD_BEFORE, followed by a
    blank, a separator or the end."""
    return (code[i] == brace and (i == 0 or code[i - 1] in _KEYWORD_BEFORE)
            and (i + 1 == len(code) or code[i + 1] in " \t\n;&|)"))
