from dan.hooks.zone_guard.function_targets import function_targets
from dan.hooks.zone_guard.segment_targets import segment_targets


def expansion_targets(toks: list[str], literal: frozenset[str]) -> dict[tuple[str, ...], list[str]]:
    parts, targets = segment_targets(toks, literal)
    function_targets(toks, parts, targets)
    return targets
