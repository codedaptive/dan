import re

from dan.hooks.zone_guard.segment_prefix import segment_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.substitution_spans import SUBSTITUTION_WORD, substitution_spans
from dan.hooks.zone_guard.zone_ref_shell import QUOTING, SEPARATORS

ESCAPE = re.compile(r"^\s*\+?\s*!?")


def _commands(text):
    try:
        return segments(tokens(text))
    except ValueError:
        return [part.split() for part in SEPARATORS.split(QUOTING.sub("", text)) if part.strip()]


def argument_commands(word: str, *, after: list[str] | None = None,
                      exported: dict[str, str] | None = None) -> tuple[list, list]:
    """Read each quoted span and command substitution as one word. Return the outer commands
    and those inside substitutions, each with its words as written, its prefix environment and the words after its
    prefix, `after` added to the last outer command's. The commands start with the exports `exported`; those inside a
    substitution also have the exports of the commands before the one holding it, or of every outer command when the
    holders cannot be told."""
    text, inners = substitution_spans(word)
    found, inside, held = [], [], []
    exported = dict(exported or {})
    commands = _commands(text)
    for index, words in enumerate(commands):
        held += [dict(exported)] * " ".join(words).count(SUBSTITUTION_WORD)
        words[0] = ESCAPE.sub("", words[0])
        if not words[0]:
            words.pop(0)
        if not words:
            continue
        added = after if after and index == len(commands) - 1 else []
        found.append((words, *segment_prefix(words + added, exported)))
    if len(held) != len(inners):
        held = [exported] * len(inners)
    for inner, before in zip(inners, held):
        outer, nested = argument_commands(inner, exported=before)
        inside += outer + nested
    return found, inside
