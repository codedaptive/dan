from collections.abc import Iterable, Mapping
from fnmatch import fnmatchcase
from os.path import basename
import re

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.deny import deny
from dan.hooks.words.expanded_words import expanded_words
from dan.hooks.words.split_assignment import split_assignment
from dan.hooks.zone_guard.no_quotes import NO_QUOTES
from dan.hooks.zone_guard.refuse_runtime_names import refuse_runtime_names
from dan.hooks.zone_guard.runtime_built import runtime_built
from dan.hooks.zone_guard.setter_names import is_setter, setter_names

_PS4 = re.compile(r"PS4(\[.*|\+)?", re.S)


def _may_name_ps4(target: str) -> bool:
    return runtime_built(target) or (any(c in target for c in "*?[") and fnmatchcase("PS4", target))


def _refuse_over_limit(expanded: list[str]) -> None:
    command = basename(expanded[0]) if expanded else None
    if command is None or is_setter(command) or declared_pairs([command]) is not None:
        deny("the guard could not expand the braces; PS4 may be set inside them")


def _refuse_nameref(words, pairs):
    nameref = words[0] != "export" and any(w[:1] == "-" and w[:2] != "--" and "n" in w for w in words[1:])
    if nameref and any(not sign or _PS4.fullmatch(name) or _PS4.fullmatch(value) or runtime_built(value)
                       for name, sign, value in pairs if name and name[:1] != "-"):
        deny("a nameref (declare -n) naming PS4, or with no target or one the shell builds, can point at PS4, "
             "which bash expands before each traced command and runs any $( ) in it; name the variable itself")


def _refuse_built_names(named, pairs, targets, appended):
    names, assigned = list(named), [target for target in targets if target != "$"]
    for name, sign, _ in pairs or ():
        (assigned if sign else names).append(name)
    if appended and names[-1:] == [appended]:
        names.pop()
    refuse_runtime_names(names, assigned=assigned)


def refuse_prompt_setting(
    prefix_value: str, words: list[str], targets: Iterable[str] = (),
    whole: Mapping[str, bool] = NO_QUOTES, *, lane: bool = False, appended: str = "",
) -> None:
    incoming = tuple(targets)
    for reading in expanded_words(words, _refuse_over_limit):
        _refuse_reading(prefix_value, reading, incoming, lane, whole if reading == words else NO_QUOTES, appended)


def _refuse_reading(
    prefix_value: str, words: list[str], incoming: tuple[str, ...], lane: bool, whole: Mapping[str, bool],
    appended: str,
) -> None:
    pairs = declared_pairs(words)
    values = [prefix_value]
    named = []
    if pairs is not None:
        _refuse_nameref(words, pairs)
        values.extend(value for name, _, value in pairs if _PS4.fullmatch(name))
    elif words:
        name, sign, value = split_assignment(words[0])
        if sign and _PS4.fullmatch(name):
            values.append(value)
        named = setter_names(basename(words[0]), words[1:], whole)
    if (any(_PS4.fullmatch(t) for t in (*incoming, *named)) or any(_may_name_ps4(t) for t in named)
            or any(map(runtime_built, values))):
        deny("bash expands PS4 before each traced command (set -x, bash -x) and runs any $( ) in it; "
             "even PS4='+ $LINENO: ' is refused; set PS4 to plain text")
    if lane:
        _refuse_built_names(named, pairs, incoming, appended)
