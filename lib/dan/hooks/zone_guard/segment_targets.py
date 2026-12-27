import re

from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

_PARAMETER = re.compile(r"\$\{([A-Za-z_]\w*)(?:\[[^]]*\])?:?=")


def _word_targets(part, literal):
    words = [word for word in part if word not in literal and "$" in word]
    return [name for word in words for name in _PARAMETER.findall(word)] + arithmetic_targets(words)


def _coproc_name(part, following):
    if len(part) > 1 or (part and following in (["{"], ["("])):
        return part[0]
    return "COPROC"


def segment_targets(
    toks: list[str], literal: frozenset[str],
) -> tuple[list[tuple[str, ...]], dict[tuple[str, ...], list[str]]]:
    parts, targets, end = [], {}, 0
    for segment in segments(toks):
        end = toks.index(segment[0], end) + len(segment)
        part = tuple(strip_keywords(segment))
        parts.append(part)
        names = _word_targets(part, literal)
        if "coproc" in segment[:len(segment) - len(part)]:
            names.append(_coproc_name(part, toks[end:end + 1]))
        if names:
            targets.setdefault(part, []).extend(names)
    if "((" in toks:
        for start, end, first, last in matched_groups(toks):
            if toks[start] == "((" and first <= last:
                targets.setdefault(parts[first], []).extend(arithmetic_targets(toks[start:end + 1]))
    return parts, targets
