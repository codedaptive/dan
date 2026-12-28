from collections.abc import Container, Iterable
from os.path import basename

from dan.hooks.words.allexport import allexport
from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.expanded_words import expanded_words
from dan.hooks.words.expands import expands
from dan.hooks.words.exports import exports
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.eval_commands import eval_commands
from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.session_guarded import session_guarded
from dan.hooks.zone_guard.setter_names import setter_names
from dan.hooks.zone_guard.special_prefix import special_prefix
from dan.hooks.zone_guard.strip_keywords import strip_keywords

ALLEXPORT = " allexport"
UNREAD_EXPORT = " unread export"
_NAMEREF = " nameref "
_EVAL_LIMIT = 65536


def _eval_commands(words: list[str], literal: frozenset[str]) -> tuple[list[list[str]], frozenset[str]] | None:
    result = eval_commands(words, literal) if sum(map(len, words)) <= _EVAL_LIMIT else None
    if result is None:
        return None
    parts, inner = result
    return [strip_prefix(strip_keywords(part))[1] for part in parts], inner


def _unread(words: list[str], literal: frozenset[str]) -> bool:
    if words[:1] == ["eval"]:
        result = _eval_commands(words, literal)
        if result is None:
            return True
        parts, inner = result
        return any(expands(part[0], inner) or _unread(part, inner) for part in parts if part)
    pairs = declared_pairs(words, exporting=True)
    return pairs is not None and any("$" in name or "`" in name for name, _, _ in pairs if not name.startswith("-"))


def _allexport(words, enabled):
    """An eval never disables allexport; unreadable text or any dollar sign or backtick enables it."""
    if words[:1] != ["eval"]:
        return allexport(words, enabled)
    result = _eval_commands(words, frozenset())
    if result is None:
        return True
    commands, _ = result
    inside = False
    for command in commands:
        inside = _allexport(command, inside)
    return enabled or inside


def _unknown_exports(exported, session):
    for name in exported.keys() | session_guarded(session):
        if not name.startswith(" "):
            exported[name] = "$" + name


def _record_setters(targets, exported, session):
    for target in targets:
        name = target.partition("[")[0]
        if not name.isidentifier() or _NAMEREF + name in exported:
            _unknown_exports(exported, session)
        elif name in exported or name in session or ALLEXPORT in exported:
            exported[name] = "$" + name


def _expanded(words, exported, session):
    return expanded_words(words, lambda _: _unknown_exports(exported, session))


def _declared(words, readings, assigned):
    declared = {}
    for reading in readings:
        for name, value in exports(reading, variables=assigned).items():
            declared[name] = value if declared.get(name, value) == value else "$" + name
    return declared | {name: "$" + name for name, _ in exports(words, variables=assigned).items() - declared.items()}


def _literal_choices(words, literal):
    kept, live = set(), set()
    for word in words:
        (kept if word in literal else live).update(brace_words(word) or ())
    return literal | (kept - live)


def _record_command(expanded, exported, session):
    command, args = basename(expanded[0]), expanded[1:]
    names = setter_names(command, args)
    if command in ("declare", "typeset", "local") and any("n" in arg for arg in args if arg.startswith("-")):
        _unknown_exports(exported, session)
        exported.update((_NAMEREF + name, "1") for name in names if name.isidentifier())
    _record_setters((name for name in names if not name.startswith("-")), exported, session)


def _record_assignments(own, exported, assigned, session):
    if assigned is not None:
        assigned.update(own)
    for name, value in own.items():
        if ALLEXPORT in exported or name in exported or name in session_guarded(session):
            exported[name] = value


def _record(raw, words, readings, own, exported, assigned, session):
    if not words and all("=" in word for word in raw):
        _record_assignments(own, exported, assigned, session)
        return
    declared = _declared(words, readings, assigned)
    special = special_prefix(raw, own)
    if assigned is not None:
        assigned.update(declared | {name: "$" + name for name in special})
    for reading in readings:
        if reading:
            _record_command(reading, exported, session)
    exported.update(declared)
    _record_setters(special, exported, session)


def _prefix(raw, exported, assigned, session):
    own, words = strip_prefix(raw)
    prefix, known = raw[:len(raw) - len(words)], (assigned or {}) | exported
    own |= {name: known[name] + value for name, value in own.items()
            if name in known and not any(word.startswith(f"{name}=") for word in prefix)}
    if any(_NAMEREF + name in exported for name in own):
        _unknown_exports(exported, session)
    return own, words


def segment_prefix(raw: list[str], exported: dict[str, str], literal: frozenset[str],
                   assigned: dict[str, str] | None = None, *, session: Container[str],
                   passed: dict[str, str] | None = None, targets: Iterable[str] = ()) -> tuple[dict, list[str]]:
    own, words = _prefix(raw, exported, assigned, session)
    if passed is not None:
        passed.update(handed_prefix(own))
    _record_setters(targets, exported, session)
    current = {name: value for name, value in (exported | own).items() if name != ALLEXPORT}
    readings = _expanded(words, exported, session)
    choices = _literal_choices(words, literal)
    if _unread(words, literal) or any(_unread(reading, choices) for reading in readings):
        exported[UNREAD_EXPORT] = "1"
    if any(_allexport(reading, ALLEXPORT in exported) for reading in (words, *readings)):
        exported[ALLEXPORT] = "1"
    else:
        exported.pop(ALLEXPORT, None)
    _record(raw, words, readings, own, exported, assigned, session)
    return current, words
