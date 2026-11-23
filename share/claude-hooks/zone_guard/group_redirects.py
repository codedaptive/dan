import re
from itertools import takewhile

from zone_guard.segments import segments


def _brackets(t, separator):
    """The group brackets the token `t` opens or closes, in order: a `{` or `}` token, each `(` and `)` of a
    separator token (`(`, `)|`, `&&(`, ...), and the `(` of a process substitution `<(` or `>(`, whose `)` closes it."""
    if t in ("{", "}"):
        return t
    if separator:
        return "".join(c for c in t if c in "()")
    return "(" if re.fullmatch(r"[<>]\(", t) else ""


def group_redirects(toks):
    """For each segment segments(toks) returns, in order, the brace groups `{ ... }` and subshells `( ... )` it is
    inside that have redirects, outer to inner, each as (the index of the group's first segment, the tokens that
    follow its closing `}` or `)` up to the next separator). The brackets are matched on the raw tokens, since
    segments() drops them; a token is a separator when segments() drops it (segments([t]) is empty) and a segment
    starts at the first token after one, which keeps the list aligned with segments() and piped_segments. A `)`
    with more of its token after it (`)|`, `))`) has no redirects. A bracket that closes the wrong kind, or closes
    nothing, leaves every segment with no group; a group never closed has no redirects."""
    groups, stack, count, inside = [], [], 0, False
    for i, t in enumerate(toks):
        separator = not segments([t])
        if not separator and not inside:
            count += 1
        inside = not separator
        marks = _brackets(t, separator)
        for k, b in enumerate(marks):
            if b in "({":
                stack.append((b, count))
                continue
            kind, first = stack.pop() if stack else ("", 0)
            if kind != {")": "(", "}": "{"}[b]:
                return [[] for _ in segments(toks)]
            last = k == len(marks) - 1 and t.endswith(b)    # nothing after the bracket in its token (`)|` has a pipe)
            redirects = list(takewhile(lambda u: segments([u]), toks[i + 1:])) if last else []
            groups.append((first, count - 1, redirects))
    return [[(first, r) for first, last, r in reversed(groups) if r and first <= j <= last] for j in range(count)]
