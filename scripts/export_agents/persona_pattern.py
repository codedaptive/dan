"""persona_pattern: one regex over persona words, whole words in any case, the longest word tried first."""
import re
from functools import cache


@cache
def persona_pattern(words: tuple[str, ...]) -> re.Pattern | None:
    """None when there are no words. A word ends where no letter, digit, `_` or `-<letter>` follows, so "adams"
    never matches inside "adams-comments" or an `_`-joined identifier. A word's `-` also matches a space or a
    bracketed tail, so "adams submind" and "adams (comments)" are the words "adams-submind" and "adams-comments"."""
    if not words:
        return None
    alternation = "|".join(_word(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])(?:{alternation})(?!\w|-\w)", re.IGNORECASE)


def _word(word: str) -> str:
    first, *rest = word.split("-")
    return re.escape(first) + "".join(rf"(?:(?:-|\s){re.escape(p)}|\s\({re.escape(p)}\))" for p in rest)
