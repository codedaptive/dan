import re

from dan.hooks.zone_guard.segments import segments
from dan.hooks.words.shell_keywords import KEYWORDS

_OPENS = {")": "(", "}": "{"}


def _command_position(t, at_command):
    """Whether the token after `t` stands where a command starts, `at_command` whether `t` does: after a separator
    other than one ending in `}` or `)` (`;`, `&`, `&&`, `||`, `|`, `(`, `{`, and the `;` that tokens() makes of a
    newline), or after a KEYWORDS word (`then`, `do`, `if`, ...) that itself stands where a command starts."""
    if not segments([t]):
        return not t.endswith(("}", ")"))
    return at_command and t in KEYWORDS


def _brackets(t, prev, after_close, at_command):
    """The group brackets the token `t` may open or close, in order, `prev` the token before it (None at the start),
    `after_close` whether `prev` closed a group and `at_command` whether `t` stands where a command starts
    (_command_position). Bash reads `{` and `}` as reserved words only where a command starts: a `{` token opens
    where a command starts, and a `}` token closes after a separator that ends a command (one ending in `;`, or in
    `&` but not `&&` or `|&`) or right after a closing `}` or `)`; elsewhere each is a word. Each `(` and `)` of a
    separator token (`(`, `)`, `&&(`, `((`, ...) is a bracket, and so is the `(` of a process substitution `<(` or
    `>(`, whose `)` closes it. The tokens are quote-stripped (tokens() reads `")"` as `)`), so a quoted bracket can
    be matched as a real one; judge_segments' reading of every redirect after a closing bracket (closer_stdins)
    covers that."""
    if t == "{":
        return t if at_command else ""
    if t == "}":
        after_separator = prev is not None and not segments([prev])
        ends = after_separator and (prev.endswith(";") or (prev.endswith("&") and not prev.endswith(("&&", "|&"))))
        return t if ends or after_close else ""
    if not segments([t]):
        return "".join(c for c in t if c in "()")
    return "(" * t.count("(") if re.fullmatch(r"\(*[<>]\(", t) else ""


def _step(b, stack, index, count):
    """Applies the bracket `b` to `stack`, the open brackets as (kind, opener index, index of the group's first segment), with
    `count` segments started so far: an opener is pushed; a closer that matches the innermost open bracket's kind
    pops it and gives its opener and first segment; any other closer is a word. None when no group closed."""
    if b in "({":
        stack.append((b, index, count))
    elif stack and stack[-1][0] == _OPENS[b]:
        return stack.pop()[1:]
    return None


def matched_groups(toks: list[str], words: frozenset[int] = frozenset()) -> list[tuple[int, int, int, int]]:
    groups, stack, count, inside, prev, closed, at_command = [], [], 0, False, None, False, True
    for i, t in enumerate(toks):
        separator = not segments([t])
        if not separator and not inside:
            count += 1
        inside = not separator
        if i in words:
            t = "word"
        marks, closed = _brackets(t, prev, closed, at_command), False
        for b in marks:
            if opened := _step(b, stack, i, count):
                start, first = opened
                closed = True
                groups.append((start, i, first, count - 1))
        prev, at_command = t, _command_position(t, at_command)
    return groups
