import os
import re

from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.interpreter_runner import interpreter_runner

_PYTHON = re.compile(
    r"\b(?:write_(?:text|bytes)|shutil\.(?:copy\w*|move|rmtree|make_archive|unpack_archive|chown)|"
    r"O_WRONLY|O_RDWR|O_CREAT|O_APPEND|O_TRUNC|"
    r"os\.(?:remove|unlink|rename|replace|link|symlink|mkdir|makedirs|rmdir|removedirs|truncate|chmod|chown|utime))\b|"
    r"\.(?:unlink|rename|mkdir|rmdir|touch|chmod|symlink_to|hardlink_to)\("
)
_NODE = re.compile(
    r"\b(?:writeFile|appendFile|createWriteStream|unlink|rm|rmdir|rename|mkdir|copyFile|cp|symlink|link|truncate|"
    r"chmod)(?:Sync)?\b"
)
_PERL = re.compile(r"`|\b(?:unlink|rename|mkdir|rmdir|symlink|link|chmod|truncate|utime|sysopen)\b")
_AWK = re.compile(r"\b(?:printf?\b[^;\n]*[>|]|system\s*\(|inplace\b)")
_WRITE_MODE = re.compile(r"""(?:,|\bmode\s*=|\.open\()\s*(['"])(?=[rbt]{0,2}[wax+])[rwaxbt+]{1,3}\1""")
_WRITE_COMMANDS = frozenset(
    "cp mv rm touch tee ln install rsync dd mkdir rmdir unlink chmod chown truncate shred".split())


def _runs_writer(cmd, text):
    return interpreter_runner(cmd, text) and any(
        os.path.basename(s) in _WRITE_COMMANDS for s in interpreter_literals(text))


def shows_write(cmd: str, text: str) -> bool:
    if _runs_writer(cmd, text):
        return True
    if cmd == "perl":
        return bool(_PERL.search(text)) or any(s.startswith((">", "+<", "+>")) for s in interpreter_literals(text))
    if cmd in ("awk", "gawk", "mawk", "nawk"):
        return bool(_AWK.search(text))
    words = _NODE if cmd == "node" else _PYTHON
    return bool(_WRITE_MODE.search(text) or words.search(text))
