from dan.hooks.words.expands import expands
from dan.hooks.words.literal_words import literal_words
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.segments import segments


def eval_commands(words: list[str], literal: frozenset[str]) -> tuple[list[list[str]], frozenset[str]] | None:
    if any(expands(word, literal) for word in words[1:]):
        return None
    text = " ".join(words[1:]).removeprefix("-- ")
    try:
        toks = tokens(text)
    except ValueError:
        return None
    return segments(toks), literal_words(text, toks)
