import re
from typing import Literal

_PYTHON_SWITCH = r"[bBdEiIOPqsSuvx]"
_PYTHON = (re.compile(rf"-{_PYTHON_SWITCH}*c(.*)", re.S), re.compile(rf"-{_PYTHON_SWITCH}*[WX]|--check-hash-based-pycs"),
           re.compile(rf"-{_PYTHON_SWITCH}+|-{_PYTHON_SWITCH}*[WX].+", re.S))
_NODE = (re.compile(r"-(?:ep?|pe?)|--(?:eval|print)(?:=(.*))?", re.S), re.compile(r"-r|--require|--import"),
         re.compile(r"--[a-z].*|-r.+|-i", re.S))
_PERL_SWITCH = r"(?:[acdfghnpstuTUvVwWX]|[0l][0-7]{0,3}+)"
_PERL = (re.compile(rf"-{_PERL_SWITCH}*[eE](.*)", re.S), re.compile(r"-I"),
         re.compile(rf"-{_PERL_SWITCH}*(?:[MmI].+|[iFCDx].*)|-{_PERL_SWITCH}+", re.S))
_RUBY_SWITCH = r"(?:[acdlnpsSvwy]|0[0-7]{0,3}+|W\d?+|T[0-7]{0,2}+|K.)"
_RUBY_LONG = r"--(?:(?:disable|enable)[-=].+|(?:yjit|jit|mjit|rjit)(?:[-=].*)?|verbose|debug|copyright|yydebug)"
_RUBY = (
    re.compile(rf"-{_RUBY_SWITCH}*e(.*)", re.S), re.compile(rf"-{_RUBY_SWITCH}*[EIr]"),
    re.compile(rf"-{_RUBY_SWITCH}+|-{_RUBY_SWITCH}*(?:[EIrF].+|x.*)|{_RUBY_LONG}", re.S),
)
_INTERPRETERS = {"python": _PYTHON, "node": _NODE, "perl": _PERL, "ruby": _RUBY}


def _inline(cmd, words, k, code):
    if code or (cmd == "node" and code is not None):
        return k, code
    return (k + 1, words[k + 1]) if k + 1 < len(words) else None


def _operand(family, words, k):
    word = words[k]
    if word == "--":
        return "stdin" if k + 1 == len(words) or words[k + 1] == "-" else None
    if word == "-":
        return "stdin"
    if family == "python" and re.fullmatch(rf"-{_PYTHON_SWITCH}*(?:m.*|V{{1,2}})", word, re.S):
        return None
    if (family, word) == ("node", "-v") or word in ("-h", "--help", "--version"):
        return None
    return k if word.startswith("-") else None


def program_source(family: str, words: list[str], start: int = 1) -> tuple[int, str] | int | Literal["stdin"] | None:
    if family not in _INTERPRETERS:
        return None
    flag, valued, plain = _INTERPRETERS[family]
    k = start
    while k < len(words):
        if match := flag.fullmatch(words[k]):
            return _inline(family, words, k, match[1])
        if valued.fullmatch(words[k]):
            k += 2
        elif plain.fullmatch(words[k]):
            k += 1
        else:
            return _operand(family, words, k)
    return "stdin" if k == len(words) else None
