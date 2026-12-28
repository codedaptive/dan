from collections.abc import Iterable
from os.path import basename
import re

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.deny import deny
from dan.hooks.words.split_assignment import split_assignment
from dan.hooks.zone_guard.setter_names import setter_names

_PS4 = re.compile(r"PS4(\[.*|\+)?", re.S)
_SETTERS = {"read", "mapfile", "readarray", "getopts", "let", "printf", "wait", "set", "zparseopts", "for", "select"}


def _expanded_words(words: list[str]) -> list[str]:
    expanded = []
    for word in words:
        choices = brace_words(word)
        if choices is None:
            command = basename(expanded[0]) if expanded else None
            if command is None or command in _SETTERS or declared_pairs([command]) is not None:
                deny("the guard could not expand the braces; PS4 may be set inside them")
            choices = [word]
        expanded.extend(choice for choice in choices if choice or not word)
    return expanded


def _refuse_nameref(words, pairs):
    nameref = words[0] != "export" and any(w[:1] == "-" and w[:2] != "--" and "n" in w for w in words[1:])
    if nameref and any(not sign or _PS4.fullmatch(name) or _PS4.fullmatch(value) or "$" in value or "`" in value
                       for name, sign, value in pairs if name[:1] != "-"):
        deny("a nameref (declare -n) naming PS4, or with no target or one the shell builds, can point at PS4, "
             "which bash expands before each traced command and runs any $( ) in it; name the variable itself")


def refuse_prompt_setting(prefix_value: str, words: list[str], targets: Iterable[str] = ()) -> None:
    words = _expanded_words(words)
    pairs = declared_pairs(words)
    values = [prefix_value]
    if pairs is not None:
        _refuse_nameref(words, pairs)
        values.extend(value for name, _, value in pairs if _PS4.fullmatch(name))
    elif words:
        name, sign, value = split_assignment(words[0])
        if sign and _PS4.fullmatch(name):
            values.append(value)
        targets = (*targets, *setter_names(basename(words[0]), words[1:]))
    if any(_PS4.fullmatch(t) for t in targets) or any("$" in value or "`" in value for value in values):
        deny("bash expands PS4 before each traced command (set -x, bash -x) and runs any $( ) in it; "
             "even PS4='+ $LINENO: ' is refused; set PS4 to plain text")
