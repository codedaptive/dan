import re

_PYTHON = (re.compile(r"-[bBdEiIOPqsSuvx]*c"), frozenset(("-W", "-X")), re.compile(r"-[bBdEiIOPqsSuvx]+"))
_NODE = (re.compile("-e"), frozenset(("-r", "--require", "--import")), re.compile(r"--[a-z].*", re.S))
_PERL_SWITCH = r"(?:[acdfgnpstuTUwWX]|[0l][0-7]{0,3}+)"
_PERL = (re.compile(rf"-{_PERL_SWITCH}*[eE]"), frozenset(("-I",)),
         re.compile(rf"-{_PERL_SWITCH}*(?:[MmI].+|i.*)|-{_PERL_SWITCH}+", re.S))
_INTERPRETERS = {"python": _PYTHON, "python3": _PYTHON, "node": _NODE, "perl": _PERL}


def program_text_index(cmd: str, words: list[str]) -> int | None:
    """Index of inline code for python or python3 -c, node -e, or perl -e/-E, including Python and Perl
    clusters ending in the code switch. A script, Python module or unknown option ends the search: a later
    switch belongs to the program. Return None if there is no separate code argument."""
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
