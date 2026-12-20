from itertools import takewhile

from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.segments import segments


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
    A closer that does not match the innermost open bracket's kind, or finds none open, is a word: nothing is closed
    and the line goes on. A group never closed has no redirects."""
    groups = [(first, last, list(takewhile(lambda u: segments([u]), toks[end + 1:])))
              for _, end, first, last in matched_groups(toks)]
    return _per_segment(groups, len(segments(toks)))
