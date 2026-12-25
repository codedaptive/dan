from dan.hooks.words.exports import exports
from dan.hooks.words.strip_prefix import strip_prefix


def segment_prefix(raw: list[str], exported: dict[str, str],
                   assigned: dict[str, str] | None = None) -> tuple[dict, list[str]]:
    own, words = strip_prefix(raw)
    prefix, known = raw[:len(raw) - len(words)], (assigned or {}) | exported
    own |= {name: known[name] + value for name, value in own.items()
            if name in known and not any(word.startswith(f"{name}=") for word in prefix)}
    current = exported | own
    declared = exports(words, variables=assigned)
    if assigned is not None:
        if not words and all("=" in word for word in raw):
            assigned.update(own)
            exported.update((name, value) for name, value in own.items() if name in exported)
        assigned.update(declared)
    exported.update(declared)
    return current, words
