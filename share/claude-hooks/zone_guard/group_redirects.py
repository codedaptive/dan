import re
from itertools import takewhile

from zone_guard.segments import segments

_OPENS = {")": "(", "}": "{"}


def _brackets(t, prev, after_close):
    """The group brackets the token `t` may open or close, in order, `prev` the token before it (None at the start)
    and `after_close` whether `prev` ended by closing a group. Bash reads `{` and `}` as reserved words only where a
    command starts: a `{` token opens at the start or after a separator other than one ending in `}` or `)` (`;`,
    `&`, `&&`, `||`, `|`, `(`, `{`, and the `;` that tokens() makes of a newline), and a `}` token closes after a
    separator that ends a command (one ending in `;`, or in `&` but not `&&` or `|&`) or right after a closing `}`
    or `)`; elsewhere each is a word. Each `(` and `)` of a separator token (`(`, `)|`, `&&(`, ...) is a bracket, and
    so is the `(` of a process substitution `<(` or `>(`, whose `)` closes it. The tokens are quote-stripped
    (tokens() reads `")"` as `)`), so a quoted bracket can be matched as a real one; judge_segments' reading of every
    redirect after a closing bracket (closer_stdins) covers that."""
    separator = not segments([t])
    after_separator = prev is not None and not segments([prev])
    if t == "{":
        return t if prev is None or (after_separator and not prev.endswith(("}", ")"))) else ""
    if t == "}":
        ends = after_separator and (prev.endswith(";") or (prev.endswith("&") and not prev.endswith(("&&", "|&"))))
        return t if ends or after_close else ""
    if separator:
        return "".join(c for c in t if c in "()")
    return "(" if re.fullmatch(r"[<>]\(", t) else ""


def _step(b, stack, count):
    """Applies the bracket `b` to `stack`, the open brackets as (kind, index of the group's first segment), with
    `count` segments started so far: an opener is pushed; a closer that matches the innermost open bracket's kind
    pops it and gives that group's first segment; any other closer is a word. None when no group closed."""
    if b in "({":
        stack.append((b, count))
    elif stack and stack[-1][0] == _OPENS[b]:
        return stack.pop()[1]
    return None


def _per_segment(groups, count):
    """For each of the `count` segments, the (first segment, redirects) of each group in `groups` (in closing order,
    as (first, last, redirects)) that holds it and has redirects, outer to inner: nested groups close inner first."""
    return [[(first, r) for first, last, r in reversed(groups) if r and first <= j <= last] for j in range(count)]


def group_redirects(toks):
    """For each segment segments(toks) returns, in order, the brace groups `{ ... }` and subshells `( ... )` it is
    inside that have redirects, outer to inner, each as (the index of the group's first segment, the tokens that
    follow its closing `}` or `)` up to the next separator). The brackets (_brackets) are matched on the raw tokens,
    since segments() drops them; a token is a separator when segments() drops it (segments([t]) is empty) and a
    segment starts at the first token after one, which keeps the list aligned with segments() and piped_segments.
    A `)` with more of its token after it (`)|`, `))`) has no redirects. A closer that does not match the innermost
    open bracket's kind, or finds none open, is a word: nothing is closed and the line goes on. A group never closed
    has no redirects."""
    groups, stack, count, inside, prev, closed = [], [], 0, False, None, False
    for i, t in enumerate(toks):
        separator = not segments([t])
        if not separator and not inside:
            count += 1
        inside = not separator
        marks, closed = _brackets(t, prev, closed), False
        for k, b in enumerate(marks):
            first = _step(b, stack, count)
            if first is not None:
                closed = k == len(marks) - 1 and t.endswith(b)    # nothing after it in its token (`)|` has a pipe)
                redirects = list(takewhile(lambda u: segments([u]), toks[i + 1:])) if closed else []
                groups.append((first, count - 1, redirects))
        prev = t
    return _per_segment(groups, count)
