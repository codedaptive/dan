import re

from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.function_targets import function_targets
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

_PARAMETER = re.compile(r"\$\{([A-Za-z_]\w*)(?:\[[^]]*\])?:?=")


def _word_targets(part, literal):
    words = [word for word in part if word not in literal and "$" in word]
    return [name for word in words for name in _PARAMETER.findall(word)] + arithmetic_targets(words)


def expansion_targets(toks: list[str], literal: frozenset[str]) -> dict[tuple[str, ...], list[str]]:
    parts = [tuple(strip_keywords(part)) for part in segments(toks)]
    targets = {part: names for part in parts if (names := _word_targets(part, literal))}
    if "((" in toks:
        for start, end, first, last in matched_groups(toks):
            if toks[start] == "((" and first <= last:
                targets.setdefault(parts[first], []).extend(arithmetic_targets(toks[start:end + 1]))
    function_targets(toks, parts, targets)
    return targets
