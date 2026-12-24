from collections.abc import Iterator
from string import ascii_letters

from dan.hooks.zone_guard.punctuation_value import PREFIX_PUNCTUATION

_OPTION_PREFIX = ascii_letters + PREFIX_PUNCTUATION


def short_option_values(word: str) -> Iterator[str]:
    if not word.startswith("-") or word.startswith("--"):
        return
    if len(word) > 2:
        yield word[2:]
    value = word[1:].lstrip(_OPTION_PREFIX)
    if value:
        yield value
