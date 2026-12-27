import re

from dan.hooks.words.literal_words import literal_words
from dan.hooks.words.substitution_spans import SUBSTITUTION_WORD, substitution_spans
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.advance_exports import advance_exports
from dan.hooks.zone_guard.segment_prefix import segment_prefix
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords
from dan.hooks.zone_guard.zone_ref_shell import QUOTING, SEPARATORS

ESCAPE = re.compile(r"^\s*\+?\s*!?")


def _commands(text):
    try:
        return segments(tokens(text))
    except ValueError:
        return [part.split() for part in SEPARATORS.split(QUOTING.sub("", text)) if part.strip()]


def _command_words(words):
    words = strip_keywords(words)
    if not words:
        return []
    words[0] = ESCAPE.sub("", words[0])
    return strip_keywords(words if words[0] else words[1:])


def argument_commands(word: str, *, after: list[str] | None = None, exported: dict[str, str] | None = None,
                      kept: list[bool] | None = None) -> tuple[list, list]:
    """Read each quoted span and command substitution as one word. Return the outer commands
    and those inside substitutions, each with leading keywords and escapes removed, its prefix environment and
    the words after its prefix, `after` added to the last outer command's. Commands start with `exported`; those inside a
    substitution also have the exports of the commands before the one holding it, or of every outer command when the
    holders cannot be told, unless `kept`, which says of each outermost substitution in order whether the shell that
    runs `word` runs it (all of them by default), says it does not."""
    text, inners = substitution_spans(word)
    found, inside, held = [], [], []
    incoming = exported or {}
    exported = dict(incoming)
    commands = _commands(text)
    literal = literal_words(text, [w for c in commands for w in c]).difference(after or ())
    for index, words in enumerate(commands):
        held += [dict(exported)] * " ".join(words).count(SUBSTITUTION_WORD)
        words = _command_words(words)
        if not words:
            continue
        added = after if after and index == len(commands) - 1 else []
        found.append((words, *segment_prefix(words + added, dict(exported), literal)))
        advance_exports(words + added, exported, literal)
    if len(held) != len(inners):
        held = [exported] * len(inners)
    for inner, before, own in zip(inners, held, kept or [True] * len(inners)):
        outer, nested = argument_commands(inner, exported=before if own else incoming)
        inside += outer + nested
    return found, inside
