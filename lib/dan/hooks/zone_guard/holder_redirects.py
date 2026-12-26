from collections.abc import Iterator

from dan.hooks.zone_guard.separator_words import separator_words


def holder_redirects(toks: list[str], groups: list[tuple[int, int, int, int]], first: int) -> Iterator[list[str]]:
    """The words after the closer of each group of `groups` (matched_groups(toks)) whose first segment is `first`, up
    to the next separator. Words ending in `$` right before another group's opener are followed by that group's own,
    and so on: in `echo $(a) $(b) < f` the `< f` after the last `$( )` is a redirect of the `echo` holding both."""
    closers = {opener: end for opener, end, _, _ in groups}
    ends = [end for _, end, start, _ in groups if start == first]
    while ends:
        end = ends.pop()
        words = separator_words(toks, end + 1)
        yield words
        opener = end + 1 + len(words)
        if words and words[-1].endswith("$") and opener in closers:
            ends.append(closers[opener])
