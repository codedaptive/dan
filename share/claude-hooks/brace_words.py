"""The words one shell word's braces expand to; part_folders.py, harness_guard/ (unknown.py, loop_readings.py,
prefix_readings.py) and zone_guard/ (write_target.py, check_copy.py, literal_paths.py, scratch_folders.py) use it."""
import re
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout

# More words than the guards judge one at a time: `{a,b}` repeated nine times gives 512. A word that expands past it
# is left to the caller to refuse, so a long run of braces cannot hide the one word that matters.
_LIMIT = 256
_SEQUENCE = re.compile(r"(-?\d+|[A-Za-z])\.\.(-?\d+|[A-Za-z])(?:\.\.(-?\d+))?")


class _TooMany(Exception):
    pass


def brace_words(word):
    """The words bash and zsh expand `word`'s braces to before the command runs, left to right: `{a,b}` gives a and
    b, a sequence `{1..3}`, `{1..9..2}` or `{a..c}` its members (zero padding not kept: the guards read the names
    around a sequence, not its numbers), nested and side-by-side groups every combination. Braces that expand to
    nothing stay as written, as the shells leave them: a group with no top-level comma and no sequence (`{a}`, `{}`),
    one with no closing brace, and a `${NAME}` (a variable, which shell_value expands later). The zone guard's words
    have lost their quotes (zone_guard/tokens.py), so a quoted brace is expanded there too (it also judges the braces kept,
    literal_paths.py); the harness guard has a quoted brace protected as a stand-in first (quoted_literal.py), so it
    stays literal. [word] when nothing expands; None
    when it would give more than _LIMIT words."""
    try:
        return _expand(word)
    except _TooMany:
        return None


def _expand(word):
    group = _first_group(word)
    if group is None:
        return [word]
    head, choices, tail = group
    middles = [m for choice in choices for m in _expand(choice)]
    tails = _expand(tail)
    if len(middles) * len(tails) > _LIMIT:
        raise _TooMany
    return [head + m + t for m in middles for t in tails]


def _first_group(word):
    """(text before, its choices, text after) for the first brace group in `word` that expands, or None."""
    i = 0
    while i < len(word):
        if word.startswith("${", i):
            close = word.find("}", i)
            i = len(word) if close < 0 else close + 1
            continue
        if word[i] == "{":
            found = _group(word, i)
            if found is not None:
                end, choices = found
                return word[:i], choices, word[end + 1:]
        i += 1
    return None


def _group(word, start):
    """(index of the closing brace, choices) for the group opened at `start`, or None when it does not expand: no
    closing brace, or a single choice that is not a sequence."""
    depth, cut, choices, i = 0, start + 1, [], start
    while i < len(word):
        if word.startswith("${", i):
            close = word.find("}", i)
            i = len(word) if close < 0 else close + 1
            continue
        c = word[i]
        depth += (c == "{") - (c == "}")
        if depth == 0:
            choices.append(word[cut:i])
            return (i, choices) if len(choices) > 1 else _as_sequence(i, choices[0])
        if c == "," and depth == 1:
            choices.append(word[cut:i])
            cut = i + 1
        i += 1
    return None


def _as_sequence(end, body):
    """(end, the members of the sequence `body`) or None when `body` is not one."""
    m = _SEQUENCE.fullmatch(body)
    kinds = {bound.lstrip("-").isdigit() for bound in (m[1], m[2])} if m else set()
    if len(kinds) != 1:
        return None
    numeric = kinds.pop()
    first, last = (int(m[1]), int(m[2])) if numeric else (ord(m[1]), ord(m[2]))
    step = abs(int(m[3] or 1)) or 1
    if abs(last - first) // step >= _LIMIT:
        raise _TooMany
    members = range(first, last + (1 if last >= first else -1), step if last >= first else -step)
    return end, [str(v) if numeric else chr(v) for v in members]
