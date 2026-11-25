import re

from zone_guard.strip_prefix import strip_prefix
from zone_guard.zone_ref_shell import _QUOTING, _SEPARATORS

# What may stand before a command at the start of a line a program hands to the shell: less's start-up command (`+`)
# and the shell escape of less, vi and others, or the shell's own negation (`!`).
_ESCAPE = re.compile(r"^\s*\+?\s*!?")


def argument_commands(word):
    """The commands the argument `word` runs if a program hands it to the shell, read as the shell would: its quotes
    and backslashes removed first (zone_ref_shell's quoting removal), then split at the shell's separators (`;`,
    `&&`, `||`, `|`, newlines, a brace group's braces), a leading `+` or `!` dropped. One (segment, envs, words) per
    command: its text, and strip_prefix's VAR= and wrapper reading of its words (`env git ...` gives git's words)."""
    found = []
    for segment in _SEPARATORS.split(_QUOTING.sub("", word)):
        segment = _ESCAPE.sub("", segment)
        if segment.strip():
            found.append((segment, *strip_prefix(segment.split())))
    return found
