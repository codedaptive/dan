from collections.abc import Container, Iterable
from os.path import basename

from dan.hooks.words.allexport import allexport
from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.expands import expands
from dan.hooks.words.exports import exports
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.eval_commands import eval_commands
from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.session_guarded import SESSION_GUARDED
from dan.hooks.zone_guard.setter_names import setter_names
from dan.hooks.zone_guard.strip_keywords import strip_keywords

ALLEXPORT = " allexport"
UNREAD_EXPORT = " unread export"
_NAMEREF = " nameref "
_SPECIAL_BUILTINS = frozenset({
    ":", ".", "break", "continue", "exec", "exit", "export", "readonly", "return", "set", "shift", "times", "trap", "unset",
})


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


def _unknown_exports(exported, session):
    for name in exported.keys() | {key for key in SESSION_GUARDED if key in session}:
        if not name.startswith(" "):
            exported[name] = "$" + name


def _record_setters(targets, exported, session):
    for target in targets:
        name = target.partition("[")[0]
        if not name.isidentifier() or _NAMEREF + name in exported:
            _unknown_exports(exported, session)
        elif name in exported or name in session or ALLEXPORT in exported:
            exported[name] = "$" + name


def _record_command(words, exported, session):
    expanded = []
    for word in words:
        choices = brace_words(word)
        if choices is None:
            _unknown_exports(exported, session)
            choices = [word]
        expanded.extend(choice for choice in choices if choice or not word)
    if not expanded:
        return
    command, args = basename(expanded[0]), expanded[1:]
    names = setter_names(command, args)
    if command in ("declare", "typeset", "local") and any("n" in arg for arg in args if arg.startswith("-")):
        _unknown_exports(exported, session)
        exported.update((_NAMEREF + name, "1") for name in names if name.isidentifier())
    _record_setters((name for name in names if not name.startswith("-")), exported, session)


def _special_prefix(raw, own):
    names = []
    for word in raw:
        if "=" not in word:
            return names if word in _SPECIAL_BUILTINS else []
        name = word.partition("=")[0].partition("[")[0].removesuffix("+")
        if name not in own:
            return []
        names.append(name)
    return []


def _record_assignments(own, exported, assigned, session):
    if assigned is not None:
        assigned.update(own)
    for name, value in own.items():
        if ALLEXPORT in exported or name in exported or (name in SESSION_GUARDED and name in session):
            exported[name] = value


def _record(raw, words, own, exported, assigned, session):
    if not words and all("=" in word for word in raw):
        _record_assignments(own, exported, assigned, session)
        return
    declared = exports(words, variables=assigned)
    special = _special_prefix(raw, own)
    if assigned is not None:
        assigned.update(declared)
        assigned.update((name, "$" + name) for name in special)
    if words:
        _record_command(words, exported, session)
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
                   assigned: dict[str, str] | None = None, *, session: Container[str] = (),
                   passed: dict[str, str] | None = None, targets: Iterable[str] = ()) -> tuple[dict, list[str]]:
    own, words = _prefix(raw, exported, assigned, session)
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
