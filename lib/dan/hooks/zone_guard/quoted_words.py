import re
from collections.abc import Mapping

from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_SPLITS_QUOTED = re.compile(r"\$[@=]|\$\{[(=]|\$\{[^}]*@|\$\w+\[")


def quoted_words(cmd: str, words: list[str], outer: Mapping[str, bool], *, rejoined: bool) -> dict[str, bool]:
    """For each of `words` (tokens(cmd)) the shell rewrites: whether quotes keep it one word everywhere on the line.
    An array expansion (`"$@"`, `"${a[@]}"`, zsh's `"${=x}"`) splits inside quotes, so it counts as unquoted. `outer`
    is the enclosing line's answer: a word unquoted there is unquoted here, and so is a word it does not hold when
    `rejoined` says `cmd` was put together from that line's words, whose quotes are then the guard's own."""
    if not any(map(shell_rewrites, words)):
        return {}
    try:
        neutral = tokens(cmd, neutral=True)
    except ValueError:
        neutral = words
    if len(neutral) != len(words):
        neutral = words
    quotes = {}
    for word, plain in zip(words, neutral):
        if shell_rewrites(word):
            whole = not shell_rewrites(plain) and not _SPLITS_QUOTED.search(word)
            quotes[word] = whole and outer.get(word, not rejoined) and quotes.get(word, True)
    return quotes
