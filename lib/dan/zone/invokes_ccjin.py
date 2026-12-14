"""Recognise ccjin in command position, not in arguments."""
import re
import shlex
from collections.abc import Iterator, Mapping
from pathlib import Path

_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_COMMAND_BREAKS = re.compile(
    r'''\\.|'[^']*'|"(?:[^"\\]|\\.)*"|&&|[<>|]&|&>|(?P<end>#[^\n]*|\n|&)''', re.DOTALL
)
_SEPARATORS = {";", "&&", "||", "|", "("}
_PREFIXES = {"{", "!", "if", "then", "else", "elif", "do", "while", "until"}


def _script_commands(script: str) -> Iterator[str]:
    script = _COMMAND_BREAKS.sub(lambda m: " ; " if m["end"] else m[0], script)
    lexer = shlex.shlex(script, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return
    position = True
    for token in tokens:
        if token in _SEPARATORS:
            position = True
        elif position:
            if token in _PREFIXES or _ASSIGNMENT.match(token) or Path(token).name == "env":
                continue
            yield token
            position = False


def invokes_ccjin(cmd: list[str], environ: Mapping[str, str]) -> bool:
    """Whether cmd or a command in its sh/bash -c script invokes ccjin or ZONE_CCJIN."""
    binary = environ.get("ZONE_CCJIN", "").strip() or "ccjin"
    words = iter(cmd)
    for word in words:
        name = Path(word).name
        if name == "env" or _ASSIGNMENT.match(word):
            continue
        if name == "ccjin" or word == binary:
            return True
        if name not in ("sh", "bash") or next(words, None) != "-c":
            return False
        return any(Path(token).name == "ccjin" or token == binary
                   for token in _script_commands(next(words, "")))
    return False
