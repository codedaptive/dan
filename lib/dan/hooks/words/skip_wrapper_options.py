import re

from dan.hooks.words.env_option import env_option
from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.words.wrapper_tables import WRAPPER_TABLES

# zsh's precommand modifiers noglob and nocorrect, the shell's `builtin` that runs the next word as its builtin, and
# its `!` that negates a pipeline's status, take no options, so a `-` word after one is never dropped as its option.
_BARE = {"noglob", "nocorrect", "builtin", "!"}


def skip_wrapper_options(base, words, i, envs):
    """The index of the word after the options of the wrapper `base` from words[i]: env's through env_option, every
    other's through wrapper_options with its WRAPPER_TABLES entry (none for _BARE's), after nice's first-word
    adjustment (`nice -5`, which macOS's nice reads as -n 5), then timeout's duration. An option the table does not name goes under
    envs[" unknown option"] (the first such word), which check_tool refuses in a lane session, unless a line is
    already there (env -S's, whose arguments these words are); the words after the options stay the command, judged
    in every session. It never refuses itself: strip_prefix runs inside other hooks too."""
    if base in _BARE:
        return i
    if base == "env":
        while i < len(words) and words[i].startswith("-"):
            i = env_option(words[i], words, i + 1, envs)
        return i
    if base == "nice" and i < len(words) and re.fullmatch(r"-[0-9]+", words[i]):
        i += 1
    read = []
    i, _ = wrapper_options(words, i, *WRAPPER_TABLES[base], every=read)
    unknown = next((word for letter, word in read if letter is None), None)
    if unknown is not None and " split" not in envs:
        envs.setdefault(" unknown option", unknown)
    if base in ("timeout", "gtimeout") and i < len(words) and re.fullmatch(r"[0-9.]+[smhd]?", words[i]):
        i += 1
    return i
