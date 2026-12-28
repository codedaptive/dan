import os
import re

from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.interpreter_runner import interpreter_runner
from dan.hooks.zone_guard.write_calls import WRITE_CALLS
from dan.hooks.zone_guard.write_mode import WRITE_MODE

_PYTHON = re.compile(
    rf"\bwrite_(?:text|bytes)\b|{WRITE_CALLS['path'].pattern}|{WRITE_CALLS['os_flags'].pattern}"
)
_AWK = re.compile(r"\b(?:printf?\b[^;\n]*[>|]|system\s*\(|inplace\b)")
_MODE_ARGUMENT = re.compile(r"(?:,|\bmode\s*[:=])\s*" + WRITE_MODE.pattern)
_PATH_OPEN = re.compile(r"\.open\(\s*" + WRITE_MODE.pattern)
_WRITE_COMMANDS = frozenset(
    "cp mv rm touch tee ln install rsync dd mkdir rmdir unlink chmod chown truncate shred".split())


def _runs_writer(cmd, text):
    if cmd in ("perl", "ruby") and text.count("`") >= 2:
        return True
    return interpreter_runner(cmd, text) and any(
        os.path.basename(word) in _WRITE_COMMANDS
        for literal in interpreter_literals(text) for word in literal.split(maxsplit=1)[:1])


def _perl_write(text):
    return bool(re.search(r"\bsysopen\b", text)) or any(
        s.startswith((">", "+<", "+>")) for s in interpreter_literals(text))


def shows_write(cmd: str, text: str) -> bool:
    if cmd in ("awk", "gawk", "mawk", "nawk"):
        return bool(_AWK.search(text))
    if _runs_writer(cmd, text) or WRITE_CALLS.get(cmd, WRITE_CALLS["python"]).search(text):
        return True
    if cmd == "perl":
        return _perl_write(text)
    if cmd == "ruby":
        return bool(re.search(r"\b(?:open|File\.new)(?:\s|\()", text) and _MODE_ARGUMENT.search(text))
    if _MODE_ARGUMENT.search(text) or _PATH_OPEN.search(text):
        return True
    return cmd != "node" and bool(_PYTHON.search(text))
