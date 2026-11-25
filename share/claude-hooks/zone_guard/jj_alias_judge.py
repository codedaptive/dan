import re

from zone_guard.zone_bookmark_sub import zone_bookmark_sub
from zone_guard.zone_bookmark_words import zone_bookmark_words

# What a value the guard cannot judge as a command may still name: jj's bookmark command or its alias b.
_NAMES_BOOKMARK = re.compile(r"bookmark|\bb\b")


def _unreadable(key, text):
    """The refusal for a value at `key` whose command the guard cannot tell, when `text` names jj bookmark; else None."""
    if not _NAMES_BOOKMARK.search(text):
        return None
    return (f"{key}: the guard cannot tell what jj will run for its value, which may name jj bookmark; a lane may not "
            "alias a command that moves, deletes or renames a bookmark")


def jj_alias_judge(key, value, value_options):
    """The refusal text, starting with `key`, for one parsed jj alias value (value_options: jj's global options that
    take a value): a list of strings, or a table whose `definition` is one, is judged as the command it runs, refused
    when it runs jj bookmark set, move, delete, forget or rename, or a bare `jj bookmark` (its subcommand comes at
    call time); any other shape by its text (refused when it holds `bookmark` or the word `b`); else None."""
    command = value.get("definition") if isinstance(value, dict) else value
    if not isinstance(command, list) or not all(isinstance(w, str) for w in command):
        return _unreadable(key, str(value))
    words = zone_bookmark_words(command, value_options)
    run = zone_bookmark_sub(words)
    # A bare `jj bookmark` alias takes its subcommand at call time too, so it is refused like set or delete.
    bare = words[:1] in (["bookmark"], ["b"]) and all(w.startswith("-") for w in words[1:])
    if run is None and not bare:
        return None
    return (f"{key}: an alias of jj bookmark {run[0] if run else '<subcommand>'} could move, delete or rename the "
            "zone bookmark with names the guard cannot see when it runs; run jj bookmark itself")
