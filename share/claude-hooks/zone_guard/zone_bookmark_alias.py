import re
import tomllib

from zone_guard.zone_bookmark_sub import zone_bookmark_sub
from zone_guard.zone_bookmark_words import zone_bookmark_words

# What a value the guard cannot judge as a command may still name: jj's bookmark command or its alias b.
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


def _unreadable(key, text):
    """The refusal for a value at `key` whose command the guard cannot tell, when `text` names jj bookmark; else None."""
    if not _NAMES_BOOKMARK.search(text):
        return None
    return (f"jj config set {key}: the guard cannot tell what jj will run for its value, which may name jj bookmark; "
            "a lane may not alias a command that moves, deletes or renames a bookmark")


def _judge(key, value, value_options):
    """The refusal for one parsed alias value at `key`: a list of strings, or a table whose `definition` is one, is
    judged as the command it runs; any other shape by its text (_unreadable)."""
    command = value.get("definition") if isinstance(value, dict) else value
    if not isinstance(command, list) or not all(isinstance(w, str) for w in command):
        return _unreadable(key, str(value))
    words = zone_bookmark_words(command, value_options)
    run = zone_bookmark_sub(words)
    # A bare `jj bookmark` alias takes its subcommand at call time too, so it is refused like set or delete.
    bare = words[:1] in (["bookmark"], ["b"]) and all(w.startswith("-") for w in words[1:])
    if run is None and not bare:
        return None
    return (f"jj config set {key}: an alias of jj bookmark {run[0] if run else '<subcommand>'} could move, delete "
            "or rename the zone bookmark with names the guard cannot see when it runs; run jj bookmark itself")


def _key_parts(key):
    """The parts of the TOML dotted key `key` as jj reads it (`"aliases".zz` and `aliases . zz` are aliases.zz), each
    lower-cased so the match is case-blind; ["aliases"] when it cannot be parsed but names aliases (judged by its
    value's text then), else []."""
    try:
        table = tomllib.loads(f"{key} = 0")
    except tomllib.TOMLDecodeError:
        return ["aliases"] if "aliases" in key.lower() else []
    parts = []
    while isinstance(table, dict) and len(table) == 1:
        name, table = next(iter(table.items()))
        parts.append(name.lower())
    return parts


def zone_bookmark_alias(words, value_options):
    """The refusal text for `jj config set <scope> aliases.NAME <value>` (words from the command word on;
    value_options: jj's global options that take a value) whose alias runs jj bookmark set, move, delete, forget or
    rename, or a bare `jj bookmark` (its subcommand comes at call time): `jj NAME` would run it later with names the
    guard cannot see then, so it is refused whatever names it carries. jj 0.47.1 takes an alias as a TOML array of
    strings or as a table `{definition = [...]}`; either list is judged the same way. Any other value (not TOML, a
    table without a list `definition`, a string, an array holding non-strings) is refused when its text holds
    `bookmark` or the word `b`, since the guard cannot tell what jj will do with it; else None. A value holding `$`
    or a backtick is refused whatever it holds: the shell expands it to a value the guard cannot see.
    Setting the whole `aliases` table at once judges each alias in it as its parsed value, the same way, and so does
    `aliases.NAME.definition`. The key is read as TOML reads a dotted key (`"aliases".zz`, `aliases . zz`).
    Other keys and other aliases: None. Not seen: aliases already in jj's config files, or written by
    `jj config edit` or another editor."""
    found = _config_set(words)
    parts = _key_parts(found[0]) if found else []
    if parts[:1] != ["aliases"]:
        return None
    key, value = found
    if "$" in value or "`" in value:
        return (f"jj config set {key}: its value holds `$` or a backtick, which the shell expands before jj reads it, "
                "so the guard cannot read the alias; write the value out")
    try:
        alias = tomllib.loads(f"x = {value}")["x"]
    except tomllib.TOMLDecodeError:
        return _unreadable(key, value)
    if parts[2:] == ["definition"]:   # aliases.NAME.definition: the list itself
        return _judge(key, {"definition": alias}, value_options)
    if len(parts) > 2:   # a deeper key the guard does not model
        return _unreadable(key, str(alias))
    if len(parts) == 2:
        return _judge(key, alias, value_options)
    if not isinstance(alias, dict):   # not a table of aliases: judged by its text alone
        return _unreadable(key, str(alias))
    return next((r for name, entry in alias.items() if (r := _judge(f"aliases.{name}", entry, value_options))), None)
