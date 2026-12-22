import os
import re

from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.substitution_spans import substitution_spans
from dan.hooks.zone_guard.zone_ref_shell import QUOTING, SEPARATORS

# What may stand before a command at the start of a line a program hands to the shell: less's start-up command (`+`)
# and the shell escape of less, vi and others, or the shell's own negation (`!`).
ESCAPE = re.compile(r"^\s*\+?\s*!?")


def argument_commands(word, *, after=None):
    """The commands the argument `word` runs if a program hands it to the shell, read as the shell would: its quotes
    and backslashes removed first (zone_ref_shell's QUOTING), each command substitution span made one word the shell
    rewrites (substitution_spans: `$(which git) branch` is two words), then split at the shell's separators (`;`,
    `&&`, `||`, `|`, newlines, a brace group's braces), a leading `+` or `!` dropped. Two lists of (segment, envs,
    words), one per command: its text, and strip_prefix's VAR= and wrapper reading of its words (`env git ...` gives
    git's words). The first holds the commands of `word` itself, the second those inside its substitution spans,
    read the same way, nested spans included."""
    text, inners = substitution_spans(QUOTING.sub("", word))
    found, inside = [], []
    segments = SEPARATORS.split(text)
    for segment in segments:
        segment = ESCAPE.sub("", segment)
        words = segment.split()
        if not words:
            continue
        if after and len(segments) == len(words) == 1 and (os.path.basename(words[0]) == "git" or "=" in words[0]):
            words.extend(after)
        found.append((segment, *strip_prefix(words)))
    for inner in inners:
        outer, nested = argument_commands(inner)
        inside += outer + nested
    return found, inside
