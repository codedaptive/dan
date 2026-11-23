import json
import re
import tomllib

from zone_guard.zone_bookmark_sub import zone_bookmark_sub
from zone_guard.zone_bookmark_words import zone_bookmark_words

# What a value the guard cannot read as TOML may still name: jj's bookmark command or its alias b.
_NAMES_BOOKMARK = re.compile(r"bookmark|\bb\b")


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


def _toml_list(entry):
    """A TOML array literal for the list `entry` (JSON's string and array syntax is valid TOML for strings)."""
    return json.dumps(entry)


def zone_bookmark_alias(words, value_options):
    """The refusal text for `jj config set <scope> aliases.NAME <value>` (words from the command word on;
    value_options: jj's global options that take a value) whose value, a TOML array, runs jj bookmark set, move,
    delete, forget or rename, or a bare `jj bookmark` (its subcommand comes at call time): `jj NAME` would run it later
    with names the guard cannot see then, so it is refused whatever names the array carries. A value that is not TOML and holds `bookmark` or the word `b` is refused too.
    Setting the whole `aliases` table at once judges each alias in it. Other keys and other aliases: None. Not seen: aliases already in jj's config files, or written by
    `jj config edit` or another editor."""
    found = _config_set(words)
    if found is None or not (found[0].lower() == "aliases" or found[0].lower().startswith("aliases.")):
        return None
    key, value = found
    try:
        alias = tomllib.loads(f"x = {value}")["x"]
    except tomllib.TOMLDecodeError:
        if _NAMES_BOOKMARK.search(value):
            return (f"jj config set {key}: the guard cannot read its value, which may name jj bookmark; "
                    "a lane may not alias a command that moves, deletes or renames a bookmark")
        return None
    if found[0].lower() == "aliases":   # the whole table at once: `aliases '{zz = [...]}'`; judge each alias
        for name, entry in (alias.items() if isinstance(alias, dict) else ()):
            refusal = zone_bookmark_alias(["config", "set", f"aliases.{name}", _toml_list(entry)], value_options)
            if refusal:
                return refusal
        return None
    if not isinstance(alias, list) or not all(isinstance(w, str) for w in alias):
        return None
    command = zone_bookmark_words(alias, value_options)
    run = zone_bookmark_sub(command)
    # A bare `jj bookmark` alias takes its subcommand at call time too, so it is refused like set or delete.
    bare = command[:1] in (["bookmark"], ["b"]) and all(w.startswith("-") for w in command[1:])
    if run is None and not bare:
        return None
    return (f"jj config set {key}: an alias of jj bookmark {run[0] if run else '<subcommand>'} could move, delete "
            "or rename the zone bookmark with names the guard cannot see when it runs; run jj bookmark itself")
