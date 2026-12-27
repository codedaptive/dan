from collections.abc import Container, Iterable
from os.path import basename

from dan.hooks.words.allexport import allexport
from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.expands import expands
from dan.hooks.words.exports import exports
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.eval_commands import eval_commands
from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.setter_names import setter_names
from dan.hooks.zone_guard.strip_keywords import strip_keywords

ALLEXPORT = " allexport"
UNREAD_EXPORT = " unread export"


def _eval_commands(words: list[str], literal: frozenset[str]) -> tuple[list[list[str]], frozenset[str]] | None:
    result = eval_commands(words, literal)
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


def _record_setters(targets, exported, session):
    for target in targets:
        name = target.partition("=")[0].partition("[")[0]
        if name in exported or name in session or (ALLEXPORT in exported and name.isidentifier()):
            exported[name] = "$" + name


def _record(raw, words, own, exported, assigned, session):
    if not words and all("=" in word for word in raw):
        if assigned is not None:
            assigned.update(own)
        exported.update((name, value) for name, value in own.items() if ALLEXPORT in exported or name in exported)
        return
    declared = exports(words, variables=assigned)
    if assigned is not None:
        assigned.update(declared)
    if words:
        _record_setters(setter_names(basename(words[0]), words[1:]), exported, session)
    exported.update(declared)


def segment_prefix(raw: list[str], exported: dict[str, str], literal: frozenset[str],
                   assigned: dict[str, str] | None = None, *, session: Container[str] = (),
                   passed: dict[str, str] | None = None, targets: Iterable[str] = ()) -> tuple[dict, list[str]]:
    own, words = strip_prefix(raw)
    prefix, known = raw[:len(raw) - len(words)], (assigned or {}) | exported
    own |= {name: known[name] + value for name, value in own.items()
            if name in known and not any(word.startswith(f"{name}=") for word in prefix)}
    if passed is not None:
        passed.update(handed_prefix(own))
    _record_setters(targets, exported, session)
    current = exported | own
    current.pop(ALLEXPORT, None)
    if _unread(words, literal):
        exported[UNREAD_EXPORT] = "1"
    if _allexport(words, ALLEXPORT in exported):
        exported[ALLEXPORT] = "1"
    else:
        exported.pop(ALLEXPORT, None)
    _record(raw, words, own, exported, assigned, session)
    return current, words
