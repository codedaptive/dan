from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.separator_words import separator_words


def _per_segment(groups, count):
    """For each of the `count` segments, the (first segment, redirects) of each group in `groups` (in closing order,
    as (first, last, redirects)) that holds it and has redirects, outer to inner: nested groups close inner first."""
    return [[(first, r) for first, last, r in reversed(groups) if r and first <= j <= last] for j in range(count)]


def group_redirects(toks: list[str], matched: list[tuple[int, int, int, int]]) -> list[list[tuple[int, list[str]]]]:
    """For each segment segments(toks) returns, in order, the brace groups `{ ... }` and subshells `( ... )` it is
    inside that have redirects, outer to inner, each as (the index of the group's first segment, the tokens that
    follow its closing `}` or `)` up to the next separator). `matched` is matched_groups(toks), in closing order; a
    group never closed is not in it and has no redirects."""
    groups = [(first, last, separator_words(toks, end + 1)) for _, end, first, last in matched]
    return _per_segment(groups, len(segments(toks)))
