# jj 0.47.1's bookmark subcommands (and their aliases) that can move a bookmark back or sideways, delete or rename it.
_SUBS = {"set": "set", "s": "set", "move": "move", "m": "move", "delete": "delete", "d": "delete",
         "forget": "forget", "f": "forget", "rename": "rename", "r": "rename"}


def zone_bookmark_sub(words):
    """(the bookmark subcommand's full name, the words after it) when `words` (from the command word on, as
    zone_bookmark_words gives them) run `jj bookmark` (or `b`) set, move, delete, forget or rename; else None."""
    if not words or words[0] not in ("bookmark", "b"):
        return None
    i = next((n for n, w in enumerate(words) if n and not w.startswith("-")), len(words))
    sub = _SUBS.get(words[i]) if i < len(words) else None
    return (sub, words[i + 1:]) if sub else None
