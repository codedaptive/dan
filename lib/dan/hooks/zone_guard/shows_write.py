import re

from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.interpreter_runner import interpreter_runner

_PYTHON = re.compile(
    r"\b(?:(?:write|mkdir|copy|symlink)\w*|\w*link_to|unlink|remove|rename|os\.replace|rmtree|rmdir|makedirs|"
    r"move|link|touch|chmod|chown|truncate|utime|O_WRONLY|O_RDWR|O_CREAT|O_APPEND|O_TRUNC)\b"
)
_NODE = re.compile(
    r"\b(?:writeFile|appendFile|createWriteStream|unlink|rm|rename|mkdir|copyFile|cp|symlink|link|truncate|chmod)\w*\b"
)
_PERL = re.compile(r"`|\b(?:unlink|rename|mkdir|rmdir|symlink|link|chmod|truncate|utime|sysopen)\b")
_AWK = re.compile(r"\b(?:printf?\b[^;\n]*[>|]|system\s*\(|inplace\b)")
_WRITE_MODE = re.compile(r"""(?:,|\bmode\s*=|\.open\()\s*(['"])(?=[rbt]{0,2}[wax+])[rwaxbt+]{1,3}\1""")


def shows_write(cmd: str, text: str) -> bool:
    if interpreter_runner(cmd, text):
        return True
    if cmd == "perl":
        return bool(_PERL.search(text)) or any(s.startswith((">", "+<", "+>")) for s in interpreter_literals(text))
    if cmd in ("awk", "gawk", "mawk", "nawk"):
        return bool(_AWK.search(text))
    words = _NODE if cmd == "node" else _PYTHON
    return bool(_WRITE_MODE.search(text) or words.search(text))
