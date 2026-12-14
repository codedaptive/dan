from collections import ChainMap

from dan.hooks.words.brace_words import brace_words
from dan.hooks.harness_guard.unquoted_value import unquoted_value
from dan.hooks.words.shell_value import shell_value

# The most ways the parts after `for` headers are judged: brace_words' limit, so nested loops cannot multiply past
# what the guard judges one word at a time.
_LIMIT = 256


def loop_readings(words: list[str], readings: list[dict], variables) -> list[dict]:
    """The loop bindings the parts after the part `words` are judged under, one dict per way they may run, given the
    `readings` the part itself ran under over the mapping `variables`. A `for NAME in WORDS` header (segments makes it
    a part of its own) gives each reading once per value of NAME (_values, read in that reading), so nested loops give
    every combination. NAME is bound to `$NAME`, which shell_value never knows, in every reading when a value cannot be
    known, there is no `in` or no value, or the combinations pass _LIMIT. Each reading it gives keeps the keys of the
    reading it came from (bash_target carries a run's folder in one). Any other part leaves `readings` as they are."""
    if words[:1] != ["for"] or len(words) < 2 or not words[1].isidentifier():
        return readings
    name, out = words[1], []
    for bound in readings:
        values = _values(words[2:], ChainMap(bound, variables))
        if not values or len(out) + len(values) > _LIMIT:
            return [{**each, name: "$" + name} for each in readings]
        out += [{**bound, name: value} for value in values]
    return out


def _values(rest, variables):
    """The values `in WORDS` (`rest`) gives NAME, as prefix_readings expands words: each word's braces (brace_words),
    then its variables from `variables` (shell_value); a pattern stays a pattern (unquoted_value), for placed() to
    read. None when there is no `in`, or a word has too many braces or a variable that cannot be known."""
    if rest[:1] != ["in"]:
        return None
    groups = [brace_words(word) for word in rest[1:]]
    if None in groups:
        return None
    values = [shell_value(word, variables) for group in groups for word in group]
    return None if None in values else [unquoted_value(value) for value in values]
