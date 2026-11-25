import re

from zone_guard.env_option import env_option
from zone_guard.wrapper_options import wrapper_options
from zone_guard.wrapper_tables import WRAPPER_TABLES

# zsh's precommand modifiers noglob and nocorrect, and the shell's `!` that negates a pipeline's status, take no
# options, so a `-` word after one is never dropped as its option.
_BARE = {"noglob", "nocorrect", "!"}


def skip_wrapper_options(base, words, i, envs):
    """The index of the word after the options of the wrapper `base` from words[i]: env's through env_option, every
    other's through wrapper_options with its WRAPPER_TABLES entry (flags only for one it does not list, none for
    _BARE's), then timeout's duration."""
    if base in _BARE:
        return i
    if base == "env":
        while i < len(words) and words[i].startswith("-"):
            i = env_option(words[i], words, i + 1, envs)
        return i
    i, _ = wrapper_options(words, i, *WRAPPER_TABLES.get(base, ("", "", {})))
    if base in ("timeout", "gtimeout") and i < len(words) and re.fullmatch(r"[0-9.]+[smhd]?", words[i]):
        i += 1
    return i
