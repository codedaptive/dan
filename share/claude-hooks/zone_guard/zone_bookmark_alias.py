from zone_guard.jj_alias_setting import jj_alias_setting


def _config_set(words):
    """(key, value) of `jj config set` (or `s`) in `words` (from the command word on), whichever scope flags
    (--user, --repo, --workspace, --file <path>) sit where; else None."""
    if not words or words[0] != "config":
        return None
    positional, i = [], 1
    while i < len(words):
        a = words[i]
        i += 1
        if a == "--":
            positional += words[i:]
            break
        if a == "--file":
            i += 1
        elif not a.startswith("-"):
            positional.append(a)
    if len(positional) < 3 or positional[0] not in ("set", "s"):
        return None
    return positional[1], positional[2]


def zone_bookmark_alias(words, value_options):
    """The refusal text for `jj config set <scope> KEY VALUE` (words from the command word on; value_options: jj's
    global options that take a value) that defines an alias jj_alias_setting refuses: one running jj bookmark set,
    move, delete, forget or rename, or a bare `jj bookmark`, would run later as `jj NAME` with names the guard
    cannot see then, so it is refused whatever names it carries. jj 0.47.1 takes an alias as a TOML array of strings
    or as a table `{definition = [...]}`. None for other keys, other aliases and other commands. Not seen: aliases
    already in jj's config files, or written by `jj config edit` or another editor."""
    found = _config_set(words)
    refusal = jj_alias_setting(*found, value_options) if found else None
    return refusal and "jj config set " + refusal
