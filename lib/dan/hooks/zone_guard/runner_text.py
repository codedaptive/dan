from collections.abc import Iterator

from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.outside_substitutions import SUBSTITUTION, outside_substitutions
from dan.hooks.zone_guard.span_end import span_end


def _outer_spans(steps: list[tuple[int, int]], scan: SubstitutionScan) -> Iterator[tuple[int, int]]:
    """The start and end in `scan`'s line of each expansion holding a substitution, found from the `steps` of an
    earlier reading of it; an expansion inside double quotes is one of its own."""
    for offset, _ in steps:
        scan.i = offset
        if scan.cmd[offset] != '"':
            if scan.expansion(False):
                yield offset, scan.i
            continue
        scan.i += 1
        while scan.cmd[scan.i:scan.i + 1] not in ("", '"'):
            start = scan.i
            got = scan.expansion(True)
            if got:
                yield start, scan.i
            scan.i += got is None


def _left_words(line: str) -> list[str]:
    """The words of `line`, each expansion in which the shell reading it runs a substitution made SUBSTITUTION."""
    scan = SubstitutionScan(line)
    scan.code(nested=False)
    out, start = [], 0
    for begin, end in _outer_spans(scan.steps, SubstitutionScan(scan.cmd)):
        out += scan.cmd[start:begin], SUBSTITUTION
        start = end
    return tokens("".join([*out, scan.cmd[start:]]))


def _left(line: str, word: str, span: str) -> bool:
    """Whether the shell reading `line`, or one running a substitution of it, leaves the substitution `span` of `word`
    as text. A word of `line` with `word` inside it is read as a line in turn. A line that cannot be read leaves it."""
    try:
        words, inners = _left_words(line), substitutions(line)
    except (ValueError, RecursionError):
        return True
    return (any(span in own and (own == word or word not in own or _left(own, word, span)) for own in words)
            or any(_left(inner, word, span) for inner in inners))


def runner_text(line: str, word: str) -> str:
    """The runner's argument `word` as the runner's shell parses it: outside_substitutions' reading, but with each
    substitution kept that the shell reading the top-level command `line` leaves as text (one in single quotes)."""
    out, start, i = [], 0, 0
    while i < len(word):
        end = span_end(word, i)
        if end is None:
            i += 1
            continue
        escaped = (i - len(word[:i].rstrip("\\"))) % 2
        if not escaped and _left(line, word, word[i:end]):
            out += outside_substitutions(word[start:i]), word[i:end]
            start = end
        i = end
    return "".join([*out, outside_substitutions(word[start:])])
