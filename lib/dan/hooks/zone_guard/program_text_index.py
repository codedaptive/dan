import re

_PYTHON = (re.compile(r"-[bBdEiIOPqsSuvx]*c"), frozenset(("-W", "-X")), re.compile(r"-[bBdEiIOPqsSuvx]+"))
_NODE = (re.compile("-e"), frozenset(("-r", "--require", "--import")), re.compile(r"--[a-z].*", re.S))
_INTERPRETERS = {"python": _PYTHON, "python3": _PYTHON, "node": _NODE}


def program_text_index(cmd: str, words: list[str]) -> int | None:
    """The index in `words` of the code argument of `python -c`, `python3 -c` (a cluster ending in c too, `-Bc`) or
    `node -e`, which is program text and not shell words; None when there is none. Only the
    interpreter's own options are read: a script, a module or an option not known here ends them, since a later `-c`
    or `-e` is that program's."""
    if cmd not in _INTERPRETERS:
        return None
    flag, valued, plain = _INTERPRETERS[cmd]
    k = 1
    while k < len(words) - 1:
        if flag.fullmatch(words[k]):
            return k + 1
        if words[k] in valued:
            k += 2
        elif plain.fullmatch(words[k]):
            k += 1
        else:
            return None
    return None
