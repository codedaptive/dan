import re

from dan.hooks.zone_guard.interpreter_family import interpreter_family

_PYTHON = (re.compile(r"-[bBdEiIOPqsSuvx]*c(.*)", re.S), frozenset(("-W", "-X")), re.compile(r"-[bBdEiIOPqsSuvx]+"))
_NODE = (re.compile(r"-[ep]|--(?:eval|print)(?:=(.*))?", re.S), frozenset(("-r", "--require", "--import")),
         re.compile(r"--[a-z].*", re.S))
_PERL_SWITCH = r"(?:[acdfghnpstuTUvVwWX]|[0l][0-7]{0,3}+)"
_PERL = (re.compile(rf"-{_PERL_SWITCH}*[eE](.*)", re.S), frozenset(("-I",)),
         re.compile(rf"-{_PERL_SWITCH}*(?:[MmI].+|[iFCDx].*)|-{_PERL_SWITCH}+", re.S))
_INTERPRETERS = {"python": _PYTHON, "node": _NODE, "perl": _PERL}


def program_text(cmd: str, words: list[str]) -> tuple[int, str] | None:
    """Index and inline code, including code attached to the switch. Stop at a script, module or unknown option."""
    cmd = interpreter_family(cmd)
    if cmd not in _INTERPRETERS:
        return None
    flag, valued, plain = _INTERPRETERS[cmd]
    k = 1
    while k < len(words):
        if match := flag.fullmatch(words[k]):
            code = match[1]
            if code or (cmd == "node" and code is not None):
                return k, code
            return (k + 1, words[k + 1]) if k + 1 < len(words) else None
        if words[k] in valued:
            k += 2
        elif plain.fullmatch(words[k]):
            k += 1
        else:
            return None
    return None
