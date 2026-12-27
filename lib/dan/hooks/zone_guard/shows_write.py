import re

_WRITE_WORD = re.compile(
    r"\b(?:(?:write|append|unlink|remove|rename|mkdir|copy|symlink|fprint|exec|spawn)\w*|"
    r"rmtree|rmdir|makedirs|move|link|touch|chmod|chown|truncate|utime|sysopen|delete|system|popen|"
    r"subprocess|inplace|createWriteStream|rmSync|rm|cp|mv)\b"
)
_WRITE_MODE = re.compile(r"""(?:,|\bmode\s*=|\.open\()\s*(['"])(?=[rbt]{0,2}[wax+])[rwaxbt+]{1,3}\1""")


def shows_write(text: str) -> bool:
    return ">" in text or "of=" in text or bool(_WRITE_MODE.search(text) or _WRITE_WORD.search(text))
