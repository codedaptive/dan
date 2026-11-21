"""The parts of a compound shell command, split where the shell splits it; harness_guard/refusal.py uses it."""
import os
import re
import shlex
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shell_text import code_only

_SEPARATORS = {";", "&&", "||", "|", "&", "|&"}


def segments(cmd: str) -> list[tuple[str, list[str], str]]:
    """The parts of a compound command as (seg, words, sep), `sep` the separator after the part ("" for the last) and
    `seg` its words joined by one space (a word holding whitespace shell-quoted). A separator inside quotes (a
    finding's --what text quoting `a > b; c | d`, moot #3838) stays in its word, and an `&` or `|` that is part of a
    redirect operator (`2>&1`, `<&3`, `&>f`, `>|f`) is not a separator. Unbalanced quotes: split on every `&&`, `||`,
    `;` and `|`, quoted or not."""
    try:
        lex = shlex.shlex(_escape_redirects(cmd), posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        lex.commenters = ""             # a mid-word '#' must not hide what follows (Nagatha, codeteam-jj #3849)
        tokens = list(lex)
    except ValueError:
        pieces = re.split(r"(&&|\|\||;|\|)", cmd)
        return [(seg, seg.split(), sep) for seg, sep in zip(pieces[::2], pieces[1::2] + [""])]
    out, words, raw = [], [], []
    for tok in tokens:
        if tok in _SEPARATORS:
            out.append((" ".join(raw), words, tok))
            words, raw = [], []
        else:
            words.append(tok)
            raw.append(shlex.quote(tok) if tok != tok.strip() or " " in tok else tok)
    out.append((" ".join(raw), words, ""))
    return out


def _escape_redirects(cmd):
    """cmd with a backslash before each `&` or `|` that touches a `<` or `>` outside quotes as part of its operator
    (`>&`, `<&`, `&>`, `>|`), so shlex reads it as a word character. shlex keeps no positions, so this is decided
    on the raw text: `cd X & >f` keeps its separator."""
    code = code_only(cmd)
    return "".join("\\" + c if _in_operator(code, i) else c for i, c in enumerate(cmd))


def _in_operator(code, i):
    """Whether the `&` or `|` at i in `code` belongs to a redirect operator."""
    prev = code[i - 1] if i else ""
    if code[i] == "|":
        return prev == ">"
    if code[i] != "&":
        return False
    return prev in ("<", ">") or (code[i + 1:i + 2] == ">" and prev != "&")
