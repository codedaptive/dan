from dan.hooks.words.allexport import allexport
from dan.hooks.words.exports import exports
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

ALLEXPORT = " allexport"


def _allexport(words, enabled):
    """Whether bare assignments are exported after the command `words`, `enabled` saying it before. The text an eval
    runs may turn that on for the commands after the eval, as text the guard cannot read or that holds `$` or a
    backtick is taken to, but never off."""
    if words[:1] != ["eval"]:
        return allexport(words, enabled)
    text = " ".join(words[1:]).removeprefix("-- ")
    if "$" in text or "`" in text:
        return True
    try:
        parts = segments(tokens(text))
    except ValueError:
        return True
    inside = False
    for part in parts:
        inside = _allexport(strip_prefix(strip_keywords(part))[1], inside)
    return enabled or inside


def _record(raw, words, own, exported, assigned):
    if not words and all("=" in word for word in raw):
        if assigned is not None:
            assigned.update(own)
        exported.update((name, value) for name, value in own.items() if ALLEXPORT in exported or name in exported)
        return
    declared = exports(words, variables=assigned)
    if assigned is not None:
        assigned.update(declared)
    exported.update(declared)


def segment_prefix(raw: list[str], exported: dict[str, str],
                   assigned: dict[str, str] | None = None) -> tuple[dict, list[str]]:
    own, words = strip_prefix(raw)
    prefix, known = raw[:len(raw) - len(words)], (assigned or {}) | exported
    own |= {name: known[name] + value for name, value in own.items()
            if name in known and not any(word.startswith(f"{name}=") for word in prefix)}
    current = exported | own
    current.pop(ALLEXPORT, None)
    if _allexport(words, ALLEXPORT in exported):
        exported[ALLEXPORT] = "1"
    else:
        exported.pop(ALLEXPORT, None)
    _record(raw, words, own, exported, assigned)
    return current, words
