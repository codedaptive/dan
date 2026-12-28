import re
from collections.abc import Container

from dan.hooks.words.literal_words import literal_words
from dan.hooks.words.substitution_spans import SUBSTITUTION_WORD, substitution_spans
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.advance_exports import advance_exports
from dan.hooks.zone_guard.expansion_targets import expansion_targets
from dan.hooks.zone_guard.segment_prefix import segment_prefix
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords
from dan.hooks.zone_guard.zone_ref_shell import QUOTING, SEPARATORS

ESCAPE = re.compile(r"^\s*\+?\s*!?")


def _commands(text):
    try:
        toks = tokens(text)
    except ValueError:
        return [part.split() for part in SEPARATORS.split(QUOTING.sub("", text)) if part.strip()], []
    return segments(toks), toks


def _command_words(words):
    words = strip_keywords(words)
    if not words:
        return []
    words[0] = ESCAPE.sub("", words[0])
    return strip_keywords(words if words[0] else words[1:])


def argument_commands(word: str, *, session: Container[str], after: list[str] | None = None,
                      exported: dict[str, str] | None = None, kept: list[bool] | None = None) -> tuple[list, list]:
    text, inners = substitution_spans(word)
    found, inside, held = [], [], []
    incoming = exported or {}
    exported = dict(incoming)
    commands, toks = _commands(text)
    literal = literal_words(text, [w for c in commands for w in c]).difference(after or ())
    targets = expansion_targets(toks, literal, text)
    for index, words in enumerate(commands):
        held += [dict(exported)] * " ".join(words).count(SUBSTITUTION_WORD)
        names = targets.get(tuple(strip_keywords(words)), ())
        words = _command_words(words)
        if not words:
            continue
        added = after if after and index == len(commands) - 1 else []
        found.append((words, *segment_prefix(words + added, dict(exported), literal, session=session, targets=names)))
        advance_exports(words + added, exported, literal, session=session, targets=names)
    if len(held) != len(inners):
        held = [exported] * len(inners)
    for inner, before, own in zip(inners, held, kept or [True] * len(inners)):
        outer, nested = argument_commands(inner, session=session, exported=before if own else incoming)
        inside += outer + nested
    return found, inside
