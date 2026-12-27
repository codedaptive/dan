from collections.abc import Iterator

from dan.hooks.words.left_words import left_words
from dan.hooks.words.span_end import span_end
from dan.hooks.words.substitutions import substitutions


def _left(line: str, word: str, span: str, nested: bool) -> bool:
    """Whether the shell reading `line`, or one running a substitution of it, leaves the substitution `span` of `word`
    as text. With `nested`, a word of `line` with `word` inside it is read as a line in turn. A line that cannot be
    read leaves it."""
    try:
        words, inners = left_words(line), substitutions(line)
    except (ValueError, RecursionError):
        return True
    return (any(span in own and (not nested or own == word or word not in own or _left(own, word, span, nested))
                for own in words)
            or any(_left(inner, word, span, nested) for inner in inners))


def runner_spans(line: str, word: str, *, nested: bool = True) -> Iterator[tuple[int, int, bool, bool]]:
    """For each outermost substitution of the runner's argument `word`: its start and end, whether an odd run of
    backslashes escapes it, and whether the shell reading the top-level command `line` leaves it as text otherwise
    (one in single quotes). Without `nested`, one inside a word of `line` is left whatever that word is, as what reads
    the word may be no shell (awk)."""
    i = 0
    while i < len(word):
        end = span_end(word, i)
        if end is None:
            i += 1
            continue
        escaped = bool((i - len(word[:i].rstrip("\\"))) % 2)
        yield i, end, escaped, not escaped and _left(line, word, word[i:end], nested)
        i = end
