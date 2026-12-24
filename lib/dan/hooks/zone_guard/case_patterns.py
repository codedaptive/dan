from itertools import groupby
import re

from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

_END = re.compile(r";(;&?|&)\(?")


def _word(toks, i):
    """Whether toks[i] exists and is a word: a token segments() keeps."""
    return i < len(toks) and bool(segments([toks[i]]))


def _commands(toks):
    """For each segment segments(toks) returns, in order, the indexes in `toks` of its words left once strip_keywords
    has run."""
    runs = [list(run) for word, run in groupby(range(len(toks)), key=lambda i: _word(toks, i)) if word]
    return [run[len(run) - len(strip_keywords([toks[i] for i in run])):] for run in runs]


def _skip_newlines(toks, i):
    """The index of the first token from `i` on that is not a `;`, which is what tokens() makes of a newline."""
    while toks[i:i + 1] == [";"]:
        i += 1
    return i


def _after_substitution(toks, i):
    """The index after the token that closes the `(` opened at toks[i], parens counted; len(toks) when none does."""
    depth = 0
    for j in range(i, len(toks)):
        depth += 0 if _word(toks, j) else toks[j].count("(") - toks[j].count(")")
        if depth <= 0:
            return j + 1
    return len(toks)


def _after_header(toks, i):
    """The index after the `in` of the case header whose `case` is toks[i]: one subject word, any unquoted `$( )` in
    it with the word glued after its `)`, newlines, then `in`. None when the words do not read so."""
    i += 2
    while toks[i - 1:i] and toks[i - 1].endswith("$") and toks[i:i + 1] and toks[i].startswith("("):
        i = _after_substitution(toks, i)
        i += _word(toks, i) and toks[i] != "in"
    i = _skip_newlines(toks, i)
    return i + 1 if toks[i:i + 1] == ["in"] else None


def _after_pattern(toks, i):
    """The index of the `)` that ends the pattern list starting at toks[i]: newlines, an optional `(`, then one word
    or several with a `|` between each two. `i` itself when the tokens do not read so, or start with `esac`."""
    j = _skip_newlines(toks, i)
    if toks[j:j + 1] == ["esac"]:
        return i
    j += toks[j:j + 1] == ["("]
    while _word(toks, j):
        if toks[j + 1:j + 2] == [")"]:
            return j + 1
        if toks[j + 1:j + 2] != ["|"]:
            return i
        j += 2
    return i


def case_patterns(toks):
    """For each segment segments(toks) returns, in order, whether it is only part of a case header (`case WORD in`) or
    of a pattern list (`a|*/b/*)`), which the shell matches and never runs. A `case` in command position (a segment's
    first word once strip_keywords has run) opens a case; a pattern list follows its `in`, and each `;;`, `;&` or
    `;;&` until the `esac` in command position that closes it; the commands after a pattern list's `)` are not marked,
    and a case among them is counted. The commands of an unquoted `$( )` in the subject are marked with the header:
    judge_substitutions judges them. Tokens are quote-stripped, so a quoted `)` or `;;` reads as the shell's own:
    a pattern list is marked only when each alternative is one word and a `)` ends it (`echo ";;"; (rm f)` keeps
    `rm f`), and whatever does not read so is left to be judged as commands. A one-word command in that place
    (`echo ";;"; ($G)`) cannot be told from a pattern and is marked. A segment is a run of tokens segments() keeps,
    which keeps the list aligned with segments(toks)."""
    commands = _commands(toks)
    heads = {run[0]: toks[run[0]] for run in commands if run}
    quiet, depth, i = set(), 0, 0
    while i < len(toks):
        start, i = i, i + 1
        after = _after_header(toks, start) if heads.get(start) == "case" else None
        if after:
            depth, i = depth + 1, after
        elif not (depth and _END.fullmatch(toks[start])):
            depth -= depth > 0 and toks[start] == "esac" and (start in heads or toks[start - 1] == "in")
            continue
        i = _after_pattern(toks, i)
        quiet.update(range(start, i))
    return [bool(run) and quiet.issuperset(run) for run in commands]
